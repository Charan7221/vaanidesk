"""When a date can't be booked, the patient hears why and gets the nearest free days (not just "no slots")."""
from datetime import datetime, timedelta

import pytest

from app.business import Business


@pytest.fixture
def frozen(business, monday):
    original = Business.now
    Business.now = lambda self: datetime(monday.year, monday.month, monday.day, 8, 0, tzinfo=self.tz)
    yield monday
    Business.now = original


async def test_beyond_the_booking_window_says_so_and_offers_days(executor, ctx, business, frozen):
    far = frozen + timedelta(days=business.booking_horizon_days + 20)
    r = await executor.run(ctx, "check_availability", {"date": far.isoformat(), "provider_id": "dr-rao"})
    assert r["available"] == []
    assert f"{business.booking_horizon_days} days ahead" in r["reason"]
    days = r["next_free_days"]
    assert days and all(d["first_times"] for d in days)
    last_ok = frozen + timedelta(days=business.booking_horizon_days)
    assert all(d["date"] <= last_ok.isoformat() for d in days)


async def test_closed_day_says_closed(executor, ctx, business, frozen):
    sunday = frozen + timedelta(days=6)
    assert not business.candidate_slots(sunday)  # sample clinic is closed on Sundays
    r = await executor.run(ctx, "check_availability", {"date": sunday.isoformat(), "provider_id": "dr-rao"})
    assert "closed on Sundays" in r["reason"] and r["next_free_days"]


async def test_doctor_without_a_date_gets_the_next_free_days(executor, ctx, frozen):
    r = await executor.run(ctx, "check_availability", {"provider_id": "dr-lakshmi"})
    assert r["date"] == frozen.isoformat() and r["next_free_days"]


async def test_past_date(executor, ctx, frozen):
    r = await executor.run(ctx, "check_availability", {"date": (frozen - timedelta(days=3)).isoformat(),
                                                        "provider_id": "dr-rao"})
    assert "already passed" in r["reason"]
