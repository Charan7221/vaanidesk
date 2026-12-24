"""Regression tests for the issues found in the December 2026 code review.

Each test reproduces a real bug: it failed before the fix and passes after it.
"""
from __future__ import annotations

import asyncio
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.business import Business
from app.db import DEFAULT_CLINIC, current_clinic
from app.main import create_app
from app.messaging import Message
from app.pipeline.session import redact_codes
from app.state import AppState
from app.tools.opd import OpdError
from app.tools.registry import ToolContext

from .conftest import next_weekday
from .fakes import FakeLLM, FakeSTT, FakeTTS
from .test_messaging import notifier

AUTH = ("admin", "secret")
PHONE = "+919000011111"  # fake test number
PARKING = b"# Parking\nFree parking is available behind the clinic building."


def build(settings) -> AppState:
    return AppState.build(settings, stt=FakeSTT(), llm=FakeLLM(), tts=FakeTTS())


# ------------------------------------------------------------------ knowledge base
async def test_saving_clinic_settings_keeps_the_knowledge_base(settings):
    """Bug: the Setup page rebuilt the clinic with an empty search index, so every question got 'I don't know'."""
    state = build(settings)
    await state.db.create_all()
    await state.load_clinics()
    await state.knowledge.add_document("parking.md", PARKING)
    assert await state.knowledge.search("parking")

    await state.save_clinic_config(DEFAULT_CLINIC, state.business)
    hits = await state.tenant(DEFAULT_CLINIC).knowledge.search("parking")
    assert hits and hits[0].chunk.source == "parking.md"
    await state.db.dispose()


async def test_other_clinics_find_their_documents_after_a_restart(settings, business):
    """Bug: at startup only the first clinic's index was loaded; other clinics searched an empty index."""
    state = build(settings)
    await state.db.create_all()
    state.add_tenant("sai", business)
    token = current_clinic.set("sai")
    try:
        await state.tenant("sai").knowledge.add_document("parking.md", PARKING)
    finally:
        current_clinic.reset(token)
    await state.db.dispose()

    restarted = build(settings)  # a fresh process on the same database
    restarted.add_tenant("sai", business)
    hits = await restarted.tenant("sai").knowledge.search("parking")  # searched from any request context
    assert hits and hits[0].chunk.source == "parking.md"
    # and the index stays per clinic: the first clinic doesn't see Sai Clinic's document
    assert await restarted.tenant(DEFAULT_CLINIC).knowledge.search("parking") == []
    await restarted.db.dispose()


# ------------------------------------------------------------------ pilot mode reschedule
def _reschedule_then_decide(settings, approve: bool) -> tuple[dict, object, object, dict]:
    state = build(settings)
    day = next_weekday(state.business, 0)
    with TestClient(create_app(settings, state)) as c:
        ctx = ToolContext(call_id="c1", channel="phone", caller_phone=PHONE)
        first = c.portal.call(state.tools.run, ctx, "book_appointment", {
            "patient_name": "Sita", "date": day.isoformat(), "time": "10:00", "provider_id": "dr-rao"})
        state.business.pilot_mode = True  # the clinic switches pilot mode on; Sita's booking is confirmed
        moved = c.portal.call(state.tools.run, ctx, "reschedule_appointment", {
            "appointment_id": first["appointment_id"], "date": day.isoformat(), "time": "11:00"})
        original = c.portal.call(state.db.get_appointment, first["appointment_id"])
        assert original.status == "booked"  # nothing is cancelled until staff decide
        pending = c.get("/api/attention", auth=AUTH).json()["pending"]
        assert c.post(f"/api/pending/appointment/{moved['appointment_id']}", auth=AUTH,
                      json={"approve": approve}).status_code == 200
        return (moved, c.portal.call(state.db.get_appointment, first["appointment_id"]),
                c.portal.call(state.db.get_appointment, moved["appointment_id"]), pending[0])


def test_rejected_reschedule_keeps_the_original_appointment(settings):
    """Bug: the original was cancelled at once; if staff rejected the new time the patient had nothing."""
    moved, original, new, pending = _reschedule_then_decide(settings, approve=False)
    assert moved["change_requested"] and moved["pending_confirmation"] and not moved["rescheduled"]
    assert "moving from" in pending["when"]
    assert original.status == "booked"
    assert new.status == "cancelled"


def test_approved_reschedule_releases_the_original_slot(settings):
    _, original, new, _ = _reschedule_then_decide(settings, approve=True)
    assert original.status == "cancelled"
    assert new.status == "booked" and new.confirmed is True


# ------------------------------------------------------------------ messaging preferences
async def test_turning_off_whatsapp_and_sms_is_respected(settings, db):
    """Bug: `phone_channels or [...]` treated an empty list (both off) as 'not set' and sent WhatsApp anyway."""
    n = notifier(settings, db)
    out = await n.send(kind="booked", msg=Message(text="Hi"), phone=PHONE, email="a@b.co", phone_channels=[])
    assert out == {"sent": ["email"], "failed": []}
    assert n.channels["whatsapp"].sent == [] and n.channels["sms"].sent == []
    assert {m.status for m in await db.messages()} == {"sent"}  # no misleading "not configured" entry
    # None still means "use the default order"
    out = await n.send(kind="booked", msg=Message(text="Hi"), phone=PHONE, use_email=False)
    assert out["sent"] == ["whatsapp"]


# ------------------------------------------------------------------ clinic configuration
@pytest.mark.parametrize("bad", [
    {"slot_minutes": 0},
    {"slot_minutes": -15},
    {"booking_horizon_days": 0},
    {"hours": {"mon": [["13:00", "09:00"]]}},
    {"hours": {"mon": [["09:00", "13:00"], ["12:00", "15:00"]]}},
    {"hours": {"mon": [["9am", "1pm"]]}},
    {"hours": {"monday": [["09:00", "13:00"]]}},
])
def test_invalid_schedules_are_rejected(business, bad):
    """Bug: slot_minutes 0 was accepted, and slot generation would then loop forever."""
    with pytest.raises(ValidationError):
        Business.model_validate({**business.model_dump(mode="json"), **bad})


def test_valid_config_still_loads(business):
    assert Business.model_validate(business.model_dump(mode="json")).slot_minutes == business.slot_minutes


# ------------------------------------------------------------------ one-time codes stay out of transcripts
@pytest.mark.parametrize("said, stored", [
    ("my code is 456789", "my code is [code]"),
    ("4 5 6 7 8 9", "[code]"),
    ("code 4567-89 please", "code [code] please"),
    ("my number is 9000011111", "my number is 9000011111"),  # a phone number is not a code
    ("Saturday at 10", "Saturday at 10"),
])
def test_codes_are_redacted(said, stored):
    assert redact_codes(said) == stored


# ------------------------------------------------------------------ OPD capacity under concurrency
async def test_simultaneous_token_requests_respect_capacity(executor, business, monkeypatch):
    """Bug: the 'is it full?' check ran before the insert, so simultaneous calls could overfill a session."""
    opd = executor.opd
    monkeypatch.setattr(opd.cfg, "max_tokens_per_session", 3)
    today = business.now().date()
    day = next(today + timedelta(days=n) for n in (1, 2) if business.opd_sessions(today + timedelta(days=n)))
    provider = business.providers[0].id

    async def ask(i: int):
        try:
            return await opd.issue(provider_id=provider, day=day, patient_name=f"P{i}",
                                   phone=f"+91900002{i:04d}")
        except OpdError as exc:  # the session is full
            return exc

    results = await asyncio.gather(*(ask(i) for i in range(8)))
    issued = [r for r in results if isinstance(r, tuple) and r[1]]
    assert len(issued) == 3
    assert sorted(t.number for t, _ in issued) == [1, 2, 3]
