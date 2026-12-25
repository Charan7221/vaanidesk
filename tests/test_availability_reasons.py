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


async def test_requested_time_gets_a_plain_yes(executor, ctx, frozen):
    """Seen live: 5:40 PM was in the list, yet the model said it was taken and offered a made-up 5:30."""
    r = await executor.run(ctx, "check_availability", {"date": frozen.isoformat(), "provider_id": "dr-rao", "time": "17:40"})
    assert r["requested_time_free"] is True and r["requested_time"] == "5:40 PM"
    assert "Don't say it is unavailable" in r["instruction"]


async def test_taken_time_offers_only_real_nearest_slots(executor, ctx, frozen, business):
    from datetime import datetime, time
    await executor.run(ctx, "book_appointment", {"patient_name": "Ravi", "date": frozen.isoformat(), "time": "17:40",
                                                 "provider_id": "dr-rao", "phone": "9000011111"})
    r = await executor.run(ctx, "check_availability", {"date": frozen.isoformat(), "provider_id": "dr-rao", "time": "17:40"})
    assert r["requested_time_free"] is False
    free = {f"{s.hour % 12 or 12}:{s.minute:02d} {'AM' if s.hour < 12 else 'PM'}"
            for s in await executor.cal.available_slots(frozen, "dr-rao")}
    assert r["nearest_free"] and set(r["nearest_free"]) <= free and "5:30 PM" not in r["nearest_free"]
    assert datetime.combine(frozen, time(17, 40), business.tz) not in await executor.cal.available_slots(frozen, "dr-rao")


def test_question_with_trailing_ellipsis():
    from app.pipeline.prompts import is_question, strip_control_notes
    assert is_question("Which doctor would you prefer? …")
    assert strip_control_notes("Which doctor would you prefer? …") == "Which doctor would you prefer?"
    assert strip_control_notes("…") == ""


def test_time_in_text():
    from app.tools.registry import _time_in
    assert _time_in("Monday 28 Dec, 5:40 PM with Dr. Lakshmi Devi, please") == "17:40"
    assert _time_in("tomorrow 11 am") == "11:00" and _time_in("12:20 pm") == "12:20" and _time_in("12 am") == "00:00"
    assert _time_in("I'm Sai, 90000 12345") is None and _time_in("at 5") is None and _time_in("") is None


async def test_picked_time_is_checked_even_if_the_model_forgets_it(executor, ctx, frozen):
    """Seen live: the patient tapped 5:40 PM and got a fresh list from 9 AM, as if they had to choose again."""
    ctx.last_user_text = f"{frozen.strftime('%A')}, 5:40 PM with Dr. Lakshmi Devi, please"
    r = await executor.run(ctx, "check_availability", {"date": frozen.isoformat(), "provider_id": "dr-lakshmi"})
    assert r["requested_time_free"] is True and r["requested_time"] == "5:40 PM"
