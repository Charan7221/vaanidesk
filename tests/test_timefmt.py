from datetime import date, datetime

from app.timefmt import clock, day_name, friendly


def test_clock():
    assert clock(datetime(2026, 12, 25, 9, 20)) == "9:20 AM"
    assert clock(datetime(2026, 12, 25, 17, 0)) == "5 PM"
    assert clock(datetime(2026, 12, 25, 0, 5)) == "12:05 AM"
    assert clock(datetime(2026, 12, 25, 12, 0)) == "12 PM"


def test_day_name():
    today = date(2026, 12, 25)
    assert day_name(today, today) == "Today"
    assert day_name(date(2026, 12, 26), today) == "Tomorrow"
    assert day_name(date(2026, 12, 24), today) == "Yesterday"
    assert day_name(date(2026, 12, 28), today) == "Mon 28 Dec"
    assert day_name(date(2027, 1, 4), today) == "Mon 4 Jan 2027"


def test_friendly():
    now = datetime(2026, 12, 25, 8, 0)
    assert friendly(datetime(2026, 12, 26, 17, 20), now) == "Tomorrow, 5:20 PM"


def test_slot():
    from app.timefmt import slot
    assert slot(datetime(2026, 12, 25, 17, 40)) == "Fri 25 Dec, 5:40 PM"
    assert slot(datetime(2026, 12, 25, 9, 0)) == "Fri 25 Dec, 9:00 AM"
