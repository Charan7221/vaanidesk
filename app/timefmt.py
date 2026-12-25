"""Times as people say them on the dashboard: "Today, 9:20 AM", "Tomorrow, 5 PM", "Mon 28 Dec, 11:40 AM"."""
from __future__ import annotations

from datetime import date, datetime


def clock(dt: datetime) -> str:
    """9:20 AM, 5 PM (no leading zero, no ':00')."""
    h = dt.hour % 12 or 12
    return f"{h}:{dt.minute:02d} {'AM' if dt.hour < 12 else 'PM'}" if dt.minute else f"{h} {'AM' if dt.hour < 12 else 'PM'}"


def day_name(d: date, today: date) -> str:
    delta = (d - today).days
    if delta == 0:
        return "Today"
    if delta == 1:
        return "Tomorrow"
    if delta == -1:
        return "Yesterday"
    return f"{d.strftime('%a')} {d.day} {d.strftime('%b')}" + (f" {d.year}" if d.year != today.year else "")


def friendly(dt: datetime, now: datetime) -> str:
    """dt and now in the clinic's time zone."""
    return f"{day_name(dt.date(), now.date())}, {clock(dt)}"


def slot(dt: datetime) -> str:
    """Fri 25 Dec, 5:40 PM: a fixed date (for messages and tool results that may be read days later)."""
    h = dt.hour % 12 or 12
    return f"{dt.strftime('%a')} {dt.day} {dt.strftime('%b')}, {h}:{dt.minute:02d} {'AM' if dt.hour < 12 else 'PM'}"
