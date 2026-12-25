"""A patient's own booking status: "waiting for the clinic", "confirmed" or "cancelled".

In pilot mode a booking waits for staff. The patient finds out by WhatsApp/SMS/email when one is set up, but
that may not be, or may fail, and a website visitor may have closed the chat. So every booking has a private
status page (/b/<booking code>), linked from the booking card and from the messages.

The booking code is the random 12-character id (48 bits), so pages can't be found by guessing; requests are
rate limited too. The page shows no phone number, email or reason for the visit, and only the first name.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse

from ..config import ROOT_DIR
from ..db import DEFAULT_CLINIC, as_utc, current_clinic
from ..security import client_ip, limiter
from ..timefmt import slot

router = APIRouter()
NO_CACHE = {"Cache-Control": "no-store"}


def status_url(base_url: str, code: str, clinic: str | None) -> str:
    """Link to the patient's status page (put in messages and on the booking card)."""
    url = f"{base_url.rstrip('/')}/b/{code}"
    return url + (f"?c={clinic}" if clinic and clinic != DEFAULT_CLINIC else "")


def _short_name(name: str) -> str:
    parts = (name or "").split()
    return " ".join([parts[0], *[p[0] + "." for p in parts[1:]]]) if parts else ""


@router.get("/b/{code}", include_in_schema=False)
async def booking_page(code: str):
    return FileResponse(ROOT_DIR / "static" / "booking.html", headers=NO_CACHE)


@router.get("/api/booking-status/{code}")
async def booking_status(code: str, request: Request, c: str | None = None) -> dict:
    if not limiter.allow(f"status:{client_ip(request.headers, request.client)}", limit=60, window_s=600):
        raise HTTPException(429, "Too many requests. Please wait a few minutes.")
    state = request.app.state.container
    clinic = c or DEFAULT_CLINIC
    if clinic not in state.tenants:
        raise HTTPException(404, "booking not found")
    code = (code or "").strip().lower()
    if not code.isalnum() or len(code) > 32:
        raise HTTPException(404, "booking not found")
    token = current_clinic.set(clinic)
    try:
        biz = state.business
        out = {"clinic": biz.name, "clinic_phone": biz.phone or biz.handoff_number, "address": biz.address}
        appt = await state.db.get_appointment(code)
        if appt:
            provider = biz.provider(appt.provider_id)
            status = ("cancelled" if appt.status != "booked" else "pending" if appt.confirmed is False else "confirmed")
            return {**out, "kind": "appointment", "status": status, "patient": _short_name(appt.patient_name),
                    "doctor": provider.name if provider else None,
                    "when": slot(as_utc(appt.start).astimezone(biz.tz))}
        tok = await state.tools.opd.get(code)
        if tok:
            provider = biz.provider(tok.provider_id)
            status = ("cancelled" if tok.status == "cancelled" else "pending" if tok.confirmed is False
                      else "done" if tok.status in ("done", "skipped") else "confirmed")
            return {**out, "kind": "token", "status": status, "patient": _short_name(tok.patient_name),
                    "doctor": provider.name if provider else None, "number": tok.number,
                    "when": f"{tok.day}, OPD from {tok.session}"}
        raise HTTPException(404, "booking not found")
    finally:
        current_clinic.reset(token)
