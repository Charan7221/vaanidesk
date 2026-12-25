"""Owner dashboard REST API (HTTP Basic auth)."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from ..auth import audit
from ..db import Appointment, Call, OpdToken, Turn, as_utc
from ..messaging import Message, valid_email
from ..phone import validate_phone
from ..pipeline.trace import breakdown
from ..security import require_admin
from ..timefmt import day_name, friendly, slot

router = APIRouter(prefix="/api", tags=["dashboard"], dependencies=[Depends(require_admin)])


def _iso(dt: datetime | None) -> str | None:
    return as_utc(dt).isoformat() if dt else None


def _call_dict(c: Call) -> dict:
    duration = (as_utc(c.ended_at) - as_utc(c.started_at)).total_seconds() if c.ended_at else None
    return {
        "id": c.id, "channel": c.channel, "caller": c.caller, "language": c.language, "status": c.status,
        "outcome": c.outcome, "summary": c.summary, "avg_latency_ms": round(c.avg_latency_ms) if c.avg_latency_ms else None,
        "turns": c.turns_count, "interruptions": c.interruptions, "started_at": _iso(c.started_at),
        "duration_s": round(duration) if duration is not None else None,
    }


def _since(request: Request, days: int) -> datetime:
    """Start of the reporting period: 'Today' = since local midnight, else the last N days."""
    biz = request.app.state.container.business
    if days <= 1:
        now = biz.now()
        return now.replace(hour=0, minute=0, second=0, microsecond=0)
    return datetime.now(UTC) - timedelta(days=days)


def _is_dead(c: Call, active: dict) -> bool:
    """A call that never finished and isn't live (e.g. the server crashed while it started)."""
    return c.status == "failed" or (c.ended_at is None and c.id not in active)


@router.get("/stats")
async def stats(request: Request, days: int = 7) -> dict:
    container = request.app.state.container
    db = container.db
    since = _since(request, days)
    async with db.session() as s:
        calls = list((await s.execute(select(Call).where(Call.started_at >= as_utc(since)))).scalars())
    failed = sum(1 for c in calls if _is_dead(c, container.active_sessions))
    calls = [c for c in calls if not _is_dead(c, container.active_sessions)]
    async with db.session() as s:
        upcoming = (await s.execute(select(func.count()).select_from(Appointment).where(
            Appointment.status == "booked", Appointment.start >= datetime.now(UTC)))).scalar_one()
    latencies = [c.avg_latency_ms for c in calls if c.avg_latency_ms]
    by_lang: dict[str, int] = {}
    by_outcome: dict[str, int] = {}
    for c in calls:
        lang = c.language or "not detected"
        by_lang[lang] = by_lang.get(lang, 0) + 1
        by_outcome[c.outcome or "in progress"] = by_outcome.get(c.outcome or "in progress", 0) + 1
    booked = by_outcome.get("booked", 0)
    tokens = by_outcome.get("token", 0)  # calls that ended with an OPD token
    return {
        "days": days,
        "since": since.isoformat(),
        "total_calls": len(calls),
        "failed_calls": failed,
        "booked": booked,
        "opd_tokens": tokens,
        "conversion_rate": round((booked + tokens) / len(calls), 3) if calls else 0,
        "transferred": by_outcome.get("transferred", 0),
        "avg_latency_ms": round(sum(latencies) / len(latencies)) if latencies else None,
        "upcoming_appointments": upcoming,
        "by_language": by_lang,
        "by_outcome": by_outcome,
        "active_calls": len(request.app.state.container.active_sessions),
        "response_time": await _response_time([c.id for c in calls], db),
    }


async def _response_time(call_ids: list[str], db) -> dict:
    """p50/p90 per stage of the caller's wait, from the timing stored on each assistant turn."""
    timings: list[dict] = []
    for i in range(0, len(call_ids), 500):  # keep SQL "IN" lists small
        async with db.session() as s:
            rows = (await s.execute(select(Turn.meta).where(Turn.call_id.in_(call_ids[i:i + 500]),
                                                            Turn.role == "assistant"))).scalars()
            timings += [m["timing"] for m in rows if isinstance(m, dict) and m.get("timing")]
    return breakdown(timings[-5000:])


@router.get("/calls")
async def list_calls(request: Request, limit: int = 50, days: int | None = None) -> list[dict]:
    container = request.app.state.container
    async with container.db.session() as s:
        q = select(Call)
        if days:
            q = q.where(Call.started_at >= as_utc(_since(request, days)))
        rows = (await s.execute(q.order_by(Call.started_at.desc()).limit(min(limit, 200)))).scalars()
        out = []
        for c in rows:
            d = _call_dict(c)
            if _is_dead(c, container.active_sessions):
                d["status"], d["outcome"] = "failed", "failed"
            out.append(d)
        return out


@router.get("/calls/{call_id}")
async def get_call(call_id: str, request: Request) -> dict:
    db = request.app.state.container.db
    async with db.session() as s:
        call = (await s.execute(select(Call).options(selectinload(Call.turns)).where(Call.id == call_id))).scalar_one_or_none()
        if not call:
            raise HTTPException(404, "call not found")
        data = _call_dict(call)
        data["turns"] = [{"role": t.role, "text": t.text, "language": t.language,
                          "latency_ms": round(t.latency_ms) if t.latency_ms else None, "meta": t.meta,
                          "at": _iso(t.created_at)} for t in call.turns]
        return data


@router.get("/appointments")
async def list_appointments(request: Request, upcoming: bool = True) -> list[dict]:
    state = request.app.state.container
    tz = state.business.tz
    async with state.db.session() as s:
        q = select(Appointment).order_by(Appointment.start)
        if upcoming:
            q = q.where(Appointment.start >= datetime.now(UTC) - timedelta(hours=1))
        rows = (await s.execute(q.limit(200))).scalars()
        out = []
        now = datetime.now(tz)
        for a in rows:
            p = state.business.provider(a.provider_id)
            out.append({"id": a.id, "patient_name": a.patient_name, "phone": a.phone, "email": a.email,
                        "status": a.status,
                        "provider": p.name if p else a.provider_id, "reason": a.reason, "call_id": a.call_id,
                        "start_local": friendly(as_utc(a.start).astimezone(tz), now)})
        return out


@router.post("/appointments/{appointment_id}/cancel")
async def cancel(appointment_id: str, request: Request) -> dict:
    appt = await request.app.state.container.calendar.cancel(appointment_id)
    if not appt:
        raise HTTPException(404, "appointment not found")
    await audit(request, "appointment.cancel", appointment_id, patient=appt.patient_name)
    return {"cancelled": True}


# ------------------------------------------------------------------ needs attention: follow-ups + pilot confirmations
@router.get("/attention")
async def attention(request: Request) -> dict:
    """What staff must act on: open follow-ups and (pilot mode) AI bookings/tokens awaiting confirmation."""
    state = request.app.state.container
    biz, tz = state.business, state.business.tz
    now = datetime.now(tz)
    follow = [{"id": f.id, "kind": f.kind, "phone": f.phone, "patient_name": f.patient_name, "reason": f.reason,
               "call_id": f.call_id, "at": friendly(as_utc(f.created_at).astimezone(tz), now)}
              for f in await state.db.follow_ups("open")]
    async with state.db.session() as s:
        appts = (await s.execute(select(Appointment).where(Appointment.confirmed.is_(False),
                                                           Appointment.status == "booked")
                                 .order_by(Appointment.start))).scalars()
        tokens = (await s.execute(select(OpdToken).where(OpdToken.confirmed.is_(False),
                                                         OpdToken.status.in_(("waiting", "in_consultation")))
                                  .order_by(OpdToken.day, OpdToken.number))).scalars()
        appts = list(appts)
        replaced = {r.id: r for r in (await s.execute(select(Appointment).where(
            Appointment.id.in_([a.replaces_id for a in appts if a.replaces_id])))).scalars()}

        def when(a: Appointment) -> str:
            text = friendly(as_utc(a.start).astimezone(tz), now)
            if (old := replaced.get(a.replaces_id)) and old.status == "booked":
                text += f" (moving from {friendly(as_utc(old.start).astimezone(tz), now)})"
            return text

        pending = [{"kind": "appointment", "id": a.id, "patient_name": a.patient_name, "phone": a.phone,
                    "doctor": (biz.provider(a.provider_id).name if biz.provider(a.provider_id) else a.provider_id),
                    "when": when(a), "call_id": a.call_id, "replaces": a.replaces_id}
                   for a in appts]
        pending += [{"kind": "token", "id": t.id, "patient_name": t.patient_name, "phone": t.phone,
                     "doctor": (biz.provider(t.provider_id).name if biz.provider(t.provider_id) else t.provider_id),
                     "when": f"Token {t.number} · {_token_when(biz, t, now)}", "call_id": t.call_id} for t in tokens]
    return {"pilot_mode": biz.pilot_mode, "follow_ups": follow, "pending": pending,
            "setup_warnings": setup_warnings(biz, state.notifier.status())}


def _token_when(biz, t, now: datetime) -> str:
    """"today, morning OPD" rather than "2026-12-25 09:00"."""
    from datetime import date as _date

    day = _date.fromisoformat(t.day)
    s = next((x for x in biz.opd_sessions(day) if x.key == t.session), None)
    return f"{day_name(day, now.date()).lower() if (day - now.date()).days in (0, 1) else day_name(day, now.date())}, " \
           f"{s.label if s else t.session} OPD"


PLACEHOLDER_NUMBERS = {"+919000000000", "+919000000001"}  # the example numbers in the clinic templates


def setup_warnings(biz, channels: dict) -> list[str]:
    """Things in the clinic's setup that will make calls or messages fail."""
    out = []
    if biz.handoff_number in PLACEHOLDER_NUMBERS or not biz.handoff_number:
        out.append("The transfer / staff number is still the example number. Callers who ask for a person and "
                   "follow-up alerts go nowhere: set it in Setup → Clinic → 'Transfer calls to'.")
    if not (channels.get("whatsapp") or channels.get("sms")):
        out.append("No WhatsApp or SMS provider is set up, so patients don't get booking confirmations or reminders "
                   "(see docs/GO_LIVE.md Step 5). They are listed under Messages to patients as \"Not set up\".")
    return out


class ResolveIn(BaseModel):
    note: str | None = None


@router.post("/follow-ups/{item_id}/done")
async def follow_up_done(item_id: str, body: ResolveIn, request: Request) -> dict:
    if not await request.app.state.container.db.resolve_follow_up(item_id, body.note):
        raise HTTPException(404, "follow-up not found")
    await audit(request, "follow_up.done", item_id, note=body.note)
    return {"done": True}


class DecisionIn(BaseModel):
    approve: bool


@router.post("/pending/{kind}/{item_id}")
async def decide(kind: str, item_id: str, body: DecisionIn, request: Request) -> dict:
    """Pilot mode: staff approve (patient gets the confirmation SMS) or reject (cancelled, patient told to call)."""
    state = request.app.state.container
    biz = state.business
    if kind == "appointment":
        appt = await state.db.get_appointment(item_id)
        if not appt or appt.status != "booked":
            raise HTTPException(404, "appointment not found")
        if not await state.db.decide_pending(Appointment, item_id, body.approve):
            raise HTTPException(409, "This booking was already approved or rejected. Refresh the page.")
        old = await state.db.get_appointment(appt.replaces_id) if appt.replaces_id else None
        old = old if old and old.status == "booked" else None
        if body.approve and old:  # a reschedule: the new time is confirmed, so release the old one
            await state.calendar.cancel(old.id)
        if not body.approve:
            await state.calendar.cancel(item_id)
        name, phone, email = appt.patient_name, appt.phone, appt.email
        what = f"appointment on {slot(as_utc(appt.start).astimezone(biz.tz))}"
        if old:
            was = slot(as_utc(old.start).astimezone(biz.tz))
            what = (f"appointment change to {slot(as_utc(appt.start).astimezone(biz.tz))}" if body.approve
                    else f"appointment change (your appointment on {was} is still booked)")
    elif kind == "token":
        if not await state.tools.opd.get(item_id):
            raise HTTPException(404, "token not found")
        if not await state.db.decide_pending(OpdToken, item_id, body.approve):
            raise HTTPException(409, "This token was already approved or rejected. Refresh the page.")
        token = await state.tools.opd.set_confirmed(item_id, body.approve)
        name, phone, email = token.patient_name, token.phone, token.email
        what = f"OPD token {token.number} on {token.day}"
    else:
        raise HTTPException(422, "kind must be appointment or token")
    told = False
    if phone or email:
        link = state.tools.status_link(item_id)
        text = (f"{biz.name}: your {what} for {name} is confirmed. Details: {link}" if body.approve else
                f"{biz.name}: sorry, we couldn't confirm your {what} for {name}. Please call us on {biz.phone}.")
        head = "Booking confirmed" if body.approve else "We couldn't confirm your booking"
        res = await state.notifier.notify_patient(biz, kind="pilot", phone=phone, email=email, msg=Message(
            text=text, subject=f"{head} · {biz.name}", title=head, lines=[("Patient", name), ("Booking", what),
                                                                         ("Clinic", biz.name), ("Phone", biz.phone)]))
        told = bool(res.get("sent"))
    if not told:
        # No WhatsApp/SMS/email set up, no contact details, or every channel failed: someone has to call, or the
        # patient never finds out. (A failed message is also retried; this makes sure it isn't forgotten.)
        await state.db.add_follow_up(
            "tell_patient", f"Tell {name} their {what} is " + ("confirmed." if body.approve else
                                                                "NOT confirmed (ask them to pick another time)."),
            phone=phone, patient_name=name)
    await audit(request, "pilot.confirm" if body.approve else "pilot.reject", f"{kind}:{item_id}", patient=name)
    return {"approved": body.approve, "patient_told": told, "phone": phone}


# ------------------------------------------------------------------ messages to patients
@router.get("/messages")
async def message_log(request: Request, limit: int = 50) -> dict:
    """Recent WhatsApp / SMS / email messages and which channels are set up."""
    state = request.app.state.container
    tz = state.business.tz
    rows = await state.db.messages(min(max(limit, 1), 200))
    return {"channels": state.notifier.status(), "messages": [{
        "at": as_utc(m.at).astimezone(tz).isoformat(), "kind": m.kind, "channel": m.channel,
        "to": m.to, "status": m.status, "error": m.error, "preview": m.preview} for m in rows]}


class MessageIn(BaseModel):
    phone: str | None = None
    email: str | None = None
    text: str
    subject: str | None = None


@router.post("/messages")
async def send_message(body: MessageIn, request: Request) -> dict:
    """Staff write to a patient (e.g. "the doctor is running late"). WhatsApp first, else SMS; and/or email."""
    state = request.app.state.container
    biz = state.business
    text = (body.text or "").strip()
    if not text:
        raise HTTPException(422, "Write a message")
    if len(text) > 1000:
        raise HTTPException(422, "Keep the message under 1000 characters")
    phone = email = None
    if body.phone and body.phone.strip():
        phone, problem = validate_phone(body.phone)
        if problem:
            raise HTTPException(422, f"Phone number: {problem}")
    if body.email and body.email.strip():
        email = valid_email(body.email)
        if not email:
            raise HTTPException(422, "That email address doesn't look right")
    if not (phone or email):
        raise HTTPException(422, "Add a phone number or an email address")
    subject = (body.subject or "").strip() or f"Message from {biz.name}"
    result = await state.notifier.send(
        kind="manual", phone=phone, email=email, phone_channels=biz.notifications.phone_channels,
        msg=Message(text=f"{biz.name}: {text}", subject=subject, title=subject,
                    footer=f"{biz.name} · {biz.phone}".strip(" ·")))
    await audit(request, "message.send", phone or email, channels=result["sent"], failed=result["failed"])
    return result
