"""Real-audio caller evals: callers SPEAK to the agent, through a simulated phone line.

The text evals (run_evals, simulate) type straight into the agent, so they never test what fails most
on real calls: speech-to-text on Telugu/Hindi names, phone numbers and dates, deciding when the caller
has finished talking, and noisy 8 kHz phone audio. Here each caller line is:

    AI caller writes the line -> Sarvam TTS speaks it (a different voice from the agent)
    -> phone line: 300-3400 Hz band, 8 kHz, mu-law codec (like Twilio/Exotel), optional background noise
    -> streamed in REAL TIME into the REAL pipeline (Sarvam STT -> end-of-turn -> LLM -> tools -> database)

Then it compares what the caller SAID with what the agent HEARD (digits, character error rate), checks
the database (was the booking made, with the right name, phone and day?), and times every reply.

    python -m evals.audio_caller                    # all personas, phone-quality line
    python -m evals.audio_caller -k telugu          # filter by name
    python -m evals.audio_caller --line browser     # clean 16 kHz microphone audio instead
    python -m evals.audio_caller --noise 10         # background noise at 10 dB SNR (lower = noisier)
    python -m evals.audio_caller --noise-file street.wav --noise 5
    python -m evals.audio_caller --save-audio       # keep what the agent heard, as WAV files
    python -m evals.audio_caller --agent-voice      # also synthesise the agent's replies (real first-audio timing)
    python -m evals.audio_caller --stt-language call   # tell speech-to-text the call's language (vs auto-detect)
    python -m evals.audio_caller --parallel 3 --repeat 3   # 18 calls, 3 at a time: numbers you can trust
    python -m evals.audio_caller --agent-llm cerebras    # is Cerebras good enough to BE the agent?

Needs SARVAM_API_KEY and OPENAI_API_KEY. Costs: Sarvam STT for every second of the call, Sarvam TTS for
caller lines (cached in evals/audio_cache/, so re-runs with the same lines are free), and LLM calls.
Writes evals/audio_report.md and evals/audio_results.json (with --tag x: audio_report-x.md, to compare runs).
"""
from __future__ import annotations

import argparse
import asyncio
import contextlib
import hashlib
import json
import re
import statistics
import tempfile
import time
import unicodedata
import wave
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from app.audio import pcm16_to_ulaw, resample_pcm16, ulaw_to_pcm16
from app.background import drain
from app.business import Business, load_business
from app.config import ROOT_DIR, Settings, get_settings
from app.db import Database, as_utc
from app.pipeline.session import CallSession, SessionDeps
from app.providers import build_cerebras_llm, build_llm, build_stt, build_tts
from app.providers.base import LLMProvider, STTProvider, TTSProvider
from app.tools.calendar import LocalCalendar
from app.tools.registry import ToolContext, ToolExecutor
from app.tools.twilio_client import TwilioClient
from app.transports.base import Transport

from .run_evals import TextOnlyTTS, build_knowledge
from .simulate import (
    CALLER,
    END,
    PacedLLM,
    QuotaExhausted,
    RateLimiter,
    _is_quota,
    caller_prompt,
    complete,
    day_values,
    run_checks,
)

HERE = Path(__file__).parent
CACHE = HERE / "audio_cache"
RUNS = HERE / "audio_runs"
FRAME_MS = 20
SOURCE_RATE = 16000  # caller lines are synthesised at 16 kHz, then sent down the chosen line
REPLY_TIMEOUT_S = 25.0  # caller stopped talking and the agent said nothing for this long: "agent silent"
SETTLE_S = 1.2  # after a reply, wait this long for a late second fragment before the caller speaks again

VOICE_RULES = """
- Your words are spoken aloud by a text-to-speech voice. Say a PHONE NUMBER digit by digit with spaces
  (like 9 8 4 8 0 2 2 3 3 4). Say dates and times in words, the way people say them ("Monday the
  twenty-eighth", "nine in the morning"), never digit by digit.
- No emojis, symbols, brackets or lists. Plain spoken sentences only.
- Listen to what the receptionist reads back. If your name, number, date or time is wrong, correct it
  (e.g. "No, my name is ..."), like a real caller would. Only say yes when it is right."""


# ================================================================== the phone line
def _fir(cutoff_hz: float, rate: int, taps: int = 101) -> np.ndarray:
    """Windowed-sinc low-pass filter."""
    n = np.arange(taps) - (taps - 1) / 2
    h = np.sinc(2 * cutoff_hz / rate * n) * np.hamming(taps)
    return h / h.sum()


def phone_band(pcm: np.ndarray, rate: int) -> np.ndarray:
    """Keep 300-3400 Hz, the band a phone call carries."""
    low = np.convolve(pcm, _fir(3400, rate), mode="same")
    return low - np.convolve(low, _fir(300, rate), mode="same")


def to_line(pcm16: bytes, line: str) -> tuple[bytes, int]:
    """Caller audio (16 kHz PCM16) as it arrives at the agent. Returns (pcm16, sample_rate)."""
    if line == "browser":
        return pcm16, SOURCE_RATE
    x = np.frombuffer(pcm16, dtype="<i2").astype(np.float32)
    x = phone_band(x, SOURCE_RATE)
    x = np.clip(x, -32768, 32767).astype("<i2").tobytes()
    narrow = resample_pcm16(x, SOURCE_RATE, 8000)
    return ulaw_to_pcm16(pcm16_to_ulaw(narrow)), 8000  # the codec Twilio and Exotel use


class Noise:
    """Continuous background noise at a fixed level, so silence between lines is noisy too (like a real line)."""

    def __init__(self, snr_db: float | None, rate: int, file: str | None = None, seed: int = 7):
        self.snr_db, self.rate = snr_db, rate
        self.rng = np.random.default_rng(seed)
        self.level = 0.0  # RMS of the noise, set from the first caller line
        self._bed: np.ndarray | None = None
        self._pos = 0
        if file:
            with wave.open(file, "rb") as w:
                raw = w.readframes(w.getnframes())
                pcm = np.frombuffer(raw, dtype="<i2").reshape(-1, w.getnchannels()).mean(axis=1).astype("<i2")
                bed = np.frombuffer(resample_pcm16(pcm.tobytes(), w.getframerate(), rate), dtype="<i2")
            bed = bed.astype(np.float32)
            self._bed = bed / (np.sqrt(np.mean(bed ** 2)) or 1.0)

    @property
    def on(self) -> bool:
        return self.snr_db is not None

    def calibrate(self, speech_pcm16: bytes) -> None:
        if not self.on or self.level:
            return
        x = np.frombuffer(speech_pcm16, dtype="<i2").astype(np.float32)
        voiced = x[np.abs(x) > 0.05 * (np.abs(x).max() or 1)]
        speech_rms = float(np.sqrt(np.mean(voiced ** 2))) if voiced.size else 3000.0
        self.level = speech_rms / (10 ** (self.snr_db / 20))

    def take(self, n: int) -> np.ndarray:
        if not self.on or not self.level:
            return np.zeros(n, np.float32)
        if self._bed is not None:
            idx = (self._pos + np.arange(n)) % len(self._bed)
            self._pos = (self._pos + n) % len(self._bed)
            return self._bed[idx] * self.level
        white = self.rng.standard_normal(n + 64).astype(np.float32)
        pinkish = np.convolve(white, np.ones(8) / 8, mode="same")[32:32 + n]  # softer, more "room" than hiss
        return pinkish / (np.sqrt(np.mean(pinkish ** 2)) or 1.0) * self.level


class PhoneLine:
    """Streams caller audio into the session in real time, 20 ms per frame, with silence (or noise) between."""

    def __init__(self, session: CallSession, rate: int, noise: Noise, speed: float = 1.0, record: bool = False):
        self.session, self.rate, self.noise, self.speed = session, rate, noise, speed
        self.frame = rate * FRAME_MS // 1000  # samples per frame
        self.queue: asyncio.Queue[bytes] = asyncio.Queue()
        self.idle = asyncio.Event()
        self.idle.set()
        self.last_voice_at = 0.0  # monotonic time the last caller frame was sent
        self.recorded: list[bytes] | None = [] if record else None
        self._task: asyncio.Task | None = None

    def start(self) -> None:
        self._task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task

    async def say(self, pcm16: bytes) -> None:
        """Queue one caller line and wait until it has been fully 'spoken' into the line."""
        self.idle.clear()
        n = self.frame * 2
        for i in range(0, len(pcm16), n):
            await self.queue.put(pcm16[i:i + n])
        await self.idle.wait()

    async def _run(self) -> None:
        period = FRAME_MS / 1000 / self.speed
        nxt = time.monotonic()
        while True:
            try:
                chunk = self.queue.get_nowait()
                voiced = True
            except asyncio.QueueEmpty:
                chunk, voiced = b"", False
                self.idle.set()
            x = np.frombuffer(chunk, dtype="<i2").astype(np.float32)
            if len(x) < self.frame:
                x = np.pad(x, (0, self.frame - len(x)))
            x = x + self.noise.take(self.frame)
            out = np.clip(x, -32768, 32767).astype("<i2").tobytes()
            await self.session.feed_audio(out)
            if self.recorded is not None:
                self.recorded.append(out)
            if voiced:
                self.last_voice_at = time.monotonic()
            nxt += period
            await asyncio.sleep(max(0.0, nxt - time.monotonic()))


# ================================================================== caller voice (cached)
class CallerVoice:
    """Speaks caller lines with Sarvam TTS. Each line is cached by its text, voice and language."""

    def __init__(self, tts: TTSProvider, voice_id: str, cache: Path | None = CACHE):
        self.tts, self.voice_id, self.cache = tts, voice_id, cache

    async def speak(self, text: str, language: str) -> bytes:
        key = hashlib.sha1(f"{self.voice_id}|{language}|{text}".encode()).hexdigest()[:20]
        path = self.cache / f"{key}.pcm" if self.cache else None
        if path and path.exists():
            return path.read_bytes()
        stream = await self.tts.open(language, SOURCE_RATE)
        await stream.send_text(text)
        await stream.finish()
        pcm = b"".join([c async for c in stream.audio()])
        await stream.close()
        if not pcm:
            raise RuntimeError(f"caller TTS returned no audio for: {text[:80]}")
        if path:
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(pcm)
        return pcm


# ================================================================== transport that keeps timings
class TimedTransport(Transport):
    channel = "eval"

    def __init__(self, rate: int):
        self.sample_rate = rate
        self.events: list[dict] = []
        self.agent_audio: list[bytes] = []

    async def send_audio(self, pcm16: bytes) -> None:
        if not self.events or self.events[-1]["type"] != "agent_audio":  # first chunk of a reply
            self.events.append({"type": "agent_audio", "t": time.monotonic()})
        self.agent_audio.append(pcm16)

    async def clear_audio(self) -> None:
        self.events.append({"type": "clear", "t": time.monotonic()})

    async def send_event(self, event: dict) -> None:
        self.events.append({**event, "t": time.monotonic()})


# ================================================================== said vs heard
_NUM_WORDS = {  # spoken digits STT sometimes writes as words
    "zero": "0", "oh": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6",
    "seven": "7", "eight": "8", "nine": "9",
    "सुन्ना": "0", "शून्य": "0", "एक": "1", "दो": "2", "तीन": "3", "चार": "4", "पांच": "5", "पाँच": "5",
    "छह": "6", "छः": "6", "सात": "7", "आठ": "8", "नौ": "9",
    "సున్నా": "0", "ఒకటి": "1", "రెండు": "2", "మూడు": "3", "నాలుగు": "4", "ఐదు": "5", "ఆరు": "6",
    "ఏడు": "7", "ఎనిమిది": "8", "తొమ్మిది": "9",
}


def digits(text: str) -> str:
    """All digits in a line, in order: ASCII, Devanagari or Telugu numerals, or spoken digit words."""
    out = []
    for tok in re.findall(r"[^\s,.;:!?()\-]+", text.lower()):  # not \w: it splits Telugu vowel signs off
        if tok in _NUM_WORDS:
            out.append(_NUM_WORDS[tok])
            continue
        out.extend(str(unicodedata.digit(ch)) for ch in tok if unicodedata.digit(ch, None) is not None)
    return "".join(out)


def _norm(text: str) -> str:
    """Lowercase, no spaces or punctuation, but KEEP combining marks: Telugu/Hindi vowel signs are marks
    (category M), and dropping them made కిరణ్ = కరణ్ and राम = रमा (str.isalnum() is False for marks)."""
    return "".join(ch for ch in unicodedata.normalize("NFC", text.casefold())
                   if unicodedata.category(ch)[0] in "LMN")


def cer(said: str, heard: str) -> float:
    """Character error rate (edit distance / length) after removing spaces and punctuation."""
    a, b = _norm(said), _norm(heard)
    if not a:
        return 0.0 if not b else 1.0
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return min(1.0, prev[-1] / len(a))


# ================================================================== one call
@dataclass
class Turn:
    said: str
    heard: list[str] = field(default_factory=list)
    reply: str = ""
    reply_ms: float | None = None  # caller stopped talking -> agent's first words (text, or audio with --agent-voice)
    answer_ms: float | None = None  # ... -> first words after the last tool call (the real answer, not "one moment")
    hear_ms: float | None = None  # caller stopped -> turn handed to the agent (speech-to-text + end-of-turn wait)
    think_ms: float | None = None  # turn handed over -> agent's first words (LLM, tools)
    speech_ms: float = 0.0

    def as_dict(self) -> dict:
        heard = " ".join(self.heard)
        # Only phone numbers are scored: the LAST 10 digits said (after a correction, the corrected number).
        # Dates and times are compared through the booking checks instead ("five" vs "5" isn't an error).
        d_said, d_heard = digits(self.said), digits(heard)
        if len(d_said) < 7:
            d_said = d_heard = ""
        d_said, d_heard = d_said[-10:], d_heard[-10:]
        return {"said": self.said, "heard": heard, "reply": self.reply,
                "reply_ms": None if self.reply_ms is None else round(self.reply_ms),
                "answer_ms": None if self.answer_ms is None else round(self.answer_ms),
                "hear_ms": None if self.hear_ms is None else round(self.hear_ms),
                "think_ms": None if self.think_ms is None else round(self.think_ms),
                "speech_ms": round(self.speech_ms), "cer": round(cer(self.said, heard), 3),
                "digits_said": d_said, "digits_heard": d_heard,
                "digits_ok": None if not d_said else d_said == d_heard,
                "split": len(self.heard) > 1, "agent_silent": not self.reply}


@dataclass
class Rig:
    """Everything a call needs, so tests can swap in fakes."""
    settings: Settings
    stt: STTProvider
    agent_llm: LLMProvider
    caller_llm: LLMProvider
    voice: CallerVoice
    agent_tts: TTSProvider | None = None
    knowledge: Any = None
    line: str = "phone"
    noise_db: float | None = None
    noise_file: str | None = None
    speed: float = 1.0  # tests only: real STT needs real time
    save_audio: bool = False
    end_of_turn_delay_ms: int | None = None


async def call(p: dict, rig: Rig, max_turns: int = 10) -> dict:
    s = rig.settings
    biz = load_business(s.business_config_path)
    days = day_values(biz)
    exp = p.get("expect", {})
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        db = Database(f"sqlite+aiosqlite:///{tmp}/audio.db")
        await db.create_all()
        try:
            return await _call(p, rig, biz, days, exp, db, max_turns)
        finally:
            await db.dispose()


async def _call(p, rig: Rig, biz: Business, days, exp, db: Database, max_turns: int) -> dict:
    s = rig.settings
    cal = LocalCalendar(db, biz)
    tools = ToolExecutor(biz, cal, TwilioClient(s.model_copy(update={"twilio_account_sid": ""})), rig.knowledge)
    caller_phone = None if p.get("caller_unknown") else CALLER
    rec = await db.create_call(channel="eval", caller=caller_phone)
    ctx = ToolContext(call_id=rec.id, channel="eval", caller_phone=caller_phone, language=p["language"])
    _, rate = to_line(b"\0\0" * 160, rig.line)
    transport = TimedTransport(rate)
    deps = SessionDeps(business=biz, db=db, stt=rig.stt, llm=rig.agent_llm, tts=rig.agent_tts or TextOnlyTTS(),
                       tools=tools, summarise=False, show_errors=True, stt_call_language=s.stt_language == "call",
                       end_of_turn_delay_ms=rig.end_of_turn_delay_ms or s.end_of_turn_delay_ms)
    session = CallSession(deps, transport, ctx)
    snr = p.get("noise_db", rig.noise_db)
    line = PhoneLine(session, rate, Noise(snr, rate, rig.noise_file), rig.speed, record=rig.save_audio)
    turns: list[Turn] = []
    ended_by = "max_turns"
    prev_done = False
    try:
        await session.start()
        line.start()
        await _wait_reply(session, transport, line, since=0, start=time.monotonic(), speed=rig.speed)
        greeting = " ".join(e["text"] for e in transport.events if e["type"] == "assistant" and e.get("final"))
        msgs = [{"role": "system", "content": caller_prompt(p, biz, days) + VOICE_RULES},
                {"role": "user", "content": greeting}]
        for _ in range(max_turns):
            if session.closed.is_set():
                ended_by = "agent"
                break
            try:
                text = await complete(rig.caller_llm, msgs)
            except Exception as exc:
                if _is_quota(f"{type(exc).__name__} {exc}"):
                    raise QuotaExhausted(str(exc)) from exc
                raise
            done = END in text
            text = text.replace(END, "").strip().strip('"')
            if text:
                pcm = await rig.voice.speak(text, p["language"])
                line.noise.calibrate(pcm)
                audio, _ = to_line(pcm, rig.line)
                turn = Turn(said=text, speech_ms=len(audio) / 2 / rate * 1000)
                turns.append(turn)
                since = len(transport.events)
                await line.say(audio)
                spoke_until = line.last_voice_at
                await _wait_reply(session, transport, line, since, spoke_until, rig.speed)
                new = transport.events[since:]
                turn.heard = [e["text"] for e in new if e["type"] == "user" and e.get("final")]
                turn.reply = " ".join(e["text"] for e in new if e["type"] == "assistant" and e.get("final"))
                kind = "agent_audio" if rig.agent_tts else "assistant"
                said_at = [e["t"] for e in new if e["type"] == kind and e["t"] >= spoke_until]
                tools_done = [e["t"] for e in new if e["type"] == "tool"]
                answer_at = [t for t in said_at if not tools_done or t >= tools_done[-1]]
                turn.reply_ms, turn.answer_ms = (_ms_after(spoke_until, said_at, rig.speed),
                                                 _ms_after(spoke_until, answer_at, rig.speed))
                if said_at:  # the turn that got the reply: the last one handed over before the agent spoke
                    handed = [e["t"] for e in new if e["type"] == "user" and e.get("final") and e["t"] <= said_at[0]]
                    if handed:
                        turn.hear_ms = max(0.0, handed[-1] - spoke_until) * 1000 * rig.speed
                        turn.think_ms = (said_at[0] - handed[-1]) * 1000 * rig.speed
                msgs += [{"role": "assistant", "content": text},
                         {"role": "user", "content": turn.reply or "(the receptionist says nothing)"}]
            # The caller wants to end. Stop if the agent hung up, or if the caller says goodbye twice in a row
            # (the agent answered the first goodbye with something else, e.g. "please tell me your name",
            # which a real caller would answer: works in any language, unlike looking for a "?").
            if done and (session.closed.is_set() or prev_done):
                ended_by = "caller"
                break
            prev_done = done
        else:
            if session.closed.is_set():
                ended_by = "agent"
    finally:
        await line.stop()
        await session.close()
        # A reply that ended the call (end_call) may still be writing to the database: let it finish
        # before the temporary database is deleted.
        if session._response is not None and not session._response.done():
            await asyncio.wait([session._response], timeout=15)
        await drain(10)

    errors = [e.get("message", "") for e in transport.events if e["type"] == "error"]
    if any(_is_quota(m) for m in errors):
        raise QuotaExhausted(next(m for m in errors if _is_quota(m)))
    tool_log = [{"name": e["name"], "args": e.get("args"), "result": e.get("result")}
                for e in transport.events if e["type"] == "tool"]
    active = await db.find_appointments()
    transcript = [{"role": "agent", "text": t.reply} for t in turns]
    checks = run_checks(exp, days, biz, tool_log, ctx.outcome or "info", active, transcript)
    if names := (exp.get("final_booking") or {}).get("name_any"):
        got = active[-1].patient_name if active else ""
        checks["name " + "/".join(names)] = any(_norm(n) in _norm(got) for n in names)
    if rig.save_audio:
        _save_audio(p["name"], line.recorded or [], rate, transport.agent_audio)
    rows = [t.as_dict() for t in turns]
    return {"name": p["name"], "language": p["language"], "line": rig.line, "noise_db": snr,
            "passed": all(checks.values()) and not errors, "checks": checks, "errors": errors[:3],
            "ended_by": ended_by, "turns": rows, "tools": tool_log,
            "booking": ({"patient_name": active[-1].patient_name, "phone": active[-1].phone,
                         "start": as_utc(active[-1].start).astimezone(biz.tz).strftime("%a %d %b %H:%M"),
                         "provider_id": active[-1].provider_id} if active else None)}


def _ms_after(start: float, times: list[float], speed: float) -> float | None:
    return (times[0] - start) * 1000 * speed if times else None


async def _wait_reply(session: CallSession, transport: TimedTransport, line: PhoneLine, since: int, start: float,
                      speed: float) -> None:
    """Wait until the agent has answered the caller's line and gone quiet (or stayed silent too long)."""
    settle, timeout = SETTLE_S / speed, REPLY_TIMEOUT_S / speed
    while True:
        await asyncio.sleep(0.02 / speed)
        now = time.monotonic()
        if session.closed.is_set():
            return
        new = transport.events[since:]
        replied = any(e["type"] == "assistant" and e.get("final") for e in new)
        busy = (session._response is not None and not session._response.done()) or bool(session._user_buf) \
            or (session._turn_timer is not None and not session._turn_timer.done())
        last = max([e["t"] for e in new] + [start])
        if replied and not busy and now - last >= settle:
            return
        if not replied and not busy and now - start >= timeout:
            return  # the agent never answered: recorded as agent_silent


def _save_audio(name: str, caller: list[bytes], rate: int, agent: list[bytes]) -> None:
    out = RUNS / name
    out.mkdir(parents=True, exist_ok=True)
    for fname, frames, r in (("heard_by_agent.wav", caller, rate), ("agent.wav", agent, rate)):
        if frames:
            with wave.open(str(out / fname), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(r)
                w.writeframes(b"".join(frames))


# ================================================================== report
def summarise(results: list[dict]) -> dict:
    rows = [t for r in results for t in r["turns"]]
    dig = [t["digits_ok"] for t in rows if t["digits_ok"] is not None]
    replies = sorted(t["reply_ms"] for t in rows if t["reply_ms"] is not None)
    answers = sorted(t["answer_ms"] for t in rows if t.get("answer_ms") is not None)

    def med(key: str) -> int | None:
        vals = [t[key] for t in rows if t.get(key) is not None]
        return round(statistics.median(vals)) if vals else None
    by_lang: dict[str, list[float]] = {}
    for r in results:
        by_lang.setdefault(r["language"], []).extend(t["cer"] for t in r["turns"])
    return {
        "calls": len(results),
        "pass_rate": round(sum(r["passed"] for r in results) / len(results), 3) if results else 0,
        "caller_lines": len(rows),
        "numbers_heard_exactly": f"{sum(dig)}/{len(dig)}" if dig else "n/a",
        "median_cer_by_language": {k: round(statistics.median(v), 3) for k, v in by_lang.items() if v},
        "split_lines": sum(t["split"] for t in rows),
        "agent_silent": sum(t["agent_silent"] for t in rows),
        "median_reply_ms": round(statistics.median(replies)) if replies else None,
        "p90_reply_ms": round(replies[int(0.9 * (len(replies) - 1))]) if replies else None,
        "median_answer_ms": round(statistics.median(answers)) if answers else None,
        "median_hear_ms": med("hear_ms"),
        "median_think_ms": med("think_ms"),
    }


def write_report(results: list[dict], meta: dict, path: Path) -> dict:
    summary = summarise(results)
    out = [f"# Audio caller evals ({meta['date']})", ""]
    if meta.get("incomplete"):
        out += [f"> **INCOMPLETE:** {meta['incomplete']}. Not every persona ran: don't compare this run's "
                "numbers with a full run.", ""]
    out += [
           f"Line: **{meta['line']}**, noise: {meta['noise']}, agent `{meta['agent_model']}`, "
           f"caller `{meta.get('caller_model', meta['agent_model'])}`"
           + (f" (backup answered {meta['backup_replies']})" if meta.get("backup_replies") else "") + ", "
           f"caller voice `{meta['voice']}`, STT `{meta['stt']}`.", "",
           "| | |", "|---|---|"]
    labels = {"pass_rate": "Calls passed", "numbers_heard_exactly": "Lines with numbers heard exactly",
              "median_cer_by_language": "Median character error rate", "split_lines": "Lines split into 2+ turns",
              "agent_silent": "Lines the agent didn't answer", "median_reply_ms": "Median reply time (ms)",
              "p90_reply_ms": "p90 reply time (ms)", "median_answer_ms": "Median time to the real answer (ms)",
              "median_hear_ms": "...of which hearing: speech-to-text + end-of-turn wait (ms)",
              "median_think_ms": "...of which thinking: LLM + tools to first words (ms)"}
    for k, label in labels.items():
        v = summary[k]
        v = f"{v:.0%}" if k == "pass_rate" else ", ".join(f"{a} {b:.0%}" for a, b in v.items()) if isinstance(v, dict) else v
        out.append(f"| {label} | {v} |")
    out += ["", "Reply time = caller stopped talking -> agent's first words "
            + ("(audio)" if meta.get("agent_voice") else "(text; add --agent-voice for audio)")
            + ", which may be a filler like \"one moment\". Answer time = the first words after the last tool call.", ""]
    for r in results:
        bad = [k for k, v in r["checks"].items() if not v]
        out += [f"## {'PASS' if r['passed'] else 'FAIL'} · {r['name']} ({r['language']}, noise {r['noise_db']})", ""]
        if bad or r["errors"]:
            out += [f"Failed: {'; '.join(bad + r['errors'])}", ""]
        if r["booking"]:
            b = r["booking"]
            out += [f"Booking: {b['patient_name']}, {b['phone']}, {b['start']}, {b['provider_id']}", ""]
        out += ["| Caller said | Agent heard | CER | Numbers | Reply / answer ms |", "|---|---|---|---|---|"]
        for t in r["turns"]:
            num = "" if t["digits_ok"] is None else ("ok" if t["digits_ok"] else f"✗ {t['digits_heard'] or '-'}")
            heard = t["heard"] or "*(nothing)*"
            if t["split"]:
                heard += " *(split)*"
            timing = f"{t['reply_ms'] or '-'}" + (f" / {t['answer_ms']}" if t.get("answer_ms") not in (None, t["reply_ms"]) else "")
            out.append(f"| {t['said']} | {heard} | {t['cer']:.0%} | {num} | {timing} |")
        out.append("")
    path.write_text("\n".join(out), encoding="utf-8")
    return summary


# ================================================================== CLI
async def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("-k", default="", help="only personas whose name contains this (comma-separated for several)")
    ap.add_argument("--personas", default=str(HERE / "audio_personas.yaml"))
    ap.add_argument("--line", choices=["phone", "browser"], default="phone")
    ap.add_argument("--noise", type=float, default=None, help="background noise, dB SNR (e.g. 20 quiet, 5 loud)")
    ap.add_argument("--noise-file", default=None, help="WAV of real background noise to loop (default: synthetic)")
    ap.add_argument("--voice", default="shubh", help="Sarvam voice for the caller (the agent uses SARVAM_TTS_SPEAKER)")
    ap.add_argument("--agent-voice", action="store_true", help="synthesise agent replies too (real first-audio time)")
    ap.add_argument("--save-audio", action="store_true", help="write evals/audio_runs/<persona>/*.wav")
    ap.add_argument("--stt-language", choices=["auto", "call"], default=None,
                    help="speech-to-text language mode (default: STT_LANGUAGE from .env). Compare both!")
    ap.add_argument("--caller-llm", choices=["auto", "main", "cerebras"], default="auto",
                    help="who plays the caller (auto: Cerebras if CEREBRAS_API_KEY is set, so the agent keeps Gemini's quota)")
    ap.add_argument("--agent-llm", choices=["main", "main+backup", "cerebras"], default="main",
                    help="the agent under test: main = OPENAI_MODEL only (honest numbers), main+backup = as in "
                         "production with the Cerebras backup, cerebras = try Cerebras as the agent")
    ap.add_argument("--tag", default="", help="name this run: writes audio_report-<tag>.md, to compare runs side by side")
    ap.add_argument("--parallel", type=int, default=1,
                    help="calls at the same time (e.g. 3: a full run in a third of the time; needs a paid LLM key)")
    ap.add_argument("--repeat", type=int, default=1, help="call each persona N times: 6 calls are too few to trust")
    ap.add_argument("--max-turns", type=int, default=10)
    ap.add_argument("--caller-model", default="")
    ap.add_argument("--rpm", type=float, default=None,
                    help="pace the CALLER's LLM requests per minute (default 12 on Gemini). The agent is never "
                         "paced, so reply times stay real")
    args = ap.parse_args()

    s = get_settings()
    missing = [k for k, v in (("SARVAM_API_KEY", s.sarvam_api_key), ("OPENAI_API_KEY", s.openai_api_key)) if not v]
    if missing:
        raise SystemExit(f"Set {', '.join(missing)} in .env to run audio evals.")
    s = s.model_copy(update={"business_config_path": s.business_config_path or str(ROOT_DIR / "config" / "business.yaml"),
                             "llm_max_retry_wait_s": 65.0, "stt_language": args.stt_language or s.stt_language})
    # auto: the caller uses whichever provider the agent DOESN'T, so the two never share one free quota
    # (sharing Cerebras's 60k tokens/min caused 50-second stalls)
    caller_on = args.caller_llm if args.caller_llm != "auto" else (
        "main" if args.agent_llm == "cerebras" else "cerebras" if s.cerebras_api_key else "main")
    if "cerebras" in (caller_on, args.agent_llm) and not s.cerebras_api_key:
        raise SystemExit("Set CEREBRAS_API_KEY in .env (free at cloud.cerebras.ai) or use --caller-llm main.")
    # 0.3, not higher: a creative caller says "fifty-nine December" and fails calls for reasons that aren't the agent's
    if caller_on == "cerebras":  # its own free quota: the agent keeps all of Gemini's
        caller_llm: LLMProvider = PacedLLM(build_cerebras_llm(s, temperature=0.3), RateLimiter(args.rpm or 0))
    else:
        rpm = args.rpm if args.rpm is not None else (12 if "generativelanguage" in s.openai_base_url else 0)
        caller_llm = PacedLLM(build_llm(s.model_copy(update={"openai_model": args.caller_model or s.openai_model,
                                                             "llm_temperature": 0.3}), fallback=False),
                              RateLimiter(rpm))
    agent_llm = {"main": lambda: build_llm(s, fallback=False), "main+backup": lambda: build_llm(s),
                 "cerebras": lambda: build_cerebras_llm(s)}[args.agent_llm]()
    voice_tts = build_tts(s.model_copy(update={"sarvam_tts_speaker": args.voice, "tts_mode": "rest",
                                               "sarvam_tts_pace": 1.0}))
    kb_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    rig = Rig(settings=s, stt=build_stt(s), agent_llm=agent_llm, caller_llm=caller_llm,
              voice=CallerVoice(voice_tts, f"{s.sarvam_tts_model}:{args.voice}"),
              agent_tts=build_tts(s) if args.agent_voice else None,
              knowledge=await build_knowledge(s, kb_dir.name), line=args.line, noise_db=args.noise,
              noise_file=args.noise_file, save_audio=args.save_audio)

    keys = [k.strip() for k in args.k.split(",")]
    personas = [p for p in yaml.safe_load(open(args.personas, encoding="utf-8")) if any(k in p["name"] for k in keys)]
    meta = {"date": date.today().isoformat(), "line": args.line, "agent_voice": args.agent_voice,
            "noise": "off" if args.noise is None else f"{args.noise:g} dB" + (f" ({args.noise_file})" if args.noise_file else ""),
            "agent_model": {"main": s.openai_model, "main+backup": f"{s.openai_model} + backup {s.cerebras_model}",
                            "cerebras": f"cerebras {s.cerebras_model}"}[args.agent_llm],
            "caller_model": f"cerebras {s.cerebras_model}" if caller_on == "cerebras" else s.openai_model,
            "voice": args.voice,
            "stt": f"{s.stt_provider} {s.sarvam_stt_model}, language {s.stt_language}"}
    print(f"Calling with {len(personas)} persona(s) x {args.repeat} over a {args.line} line, {args.parallel} at a time "
          "(real time: each call takes 1-2 minutes)...")

    results: list[dict] = []
    suffix = f"-{re.sub(r'[^A-Za-z0-9_-]', '', args.tag)}" if args.tag else ""
    report, raw = HERE / f"audio_report{suffix}.md", HERE / f"audio_results{suffix}.json"

    order = {p["name"]: i for i, p in enumerate(personas)}

    def save() -> dict:
        results.sort(key=lambda r: order.get(r["name"], 0))  # parallel calls finish in any order
        summary = write_report(results, meta, report)
        raw.write_text(json.dumps({"summary": summary, "meta": meta, "results": results},
                                                            indent=2, ensure_ascii=False, default=str),
                                                 encoding="utf-8")
        return summary

    gate = asyncio.Semaphore(max(1, args.parallel))
    stop = asyncio.Event()

    async def one(p: dict) -> None:
        async with gate:
            if stop.is_set():
                return
            t0 = time.perf_counter()
            try:
                r = await call(p, rig, args.max_turns)
            except QuotaExhausted as exc:
                if not stop.is_set():
                    print(f"\nStopped at '{p['name']}': the LLM rate limit / quota is used up ({str(exc)[:120]}). "
                          "Results so far are saved.")
                stop.set()
                meta["incomplete"] = f"stopped by the LLM quota at {p['name']}"
                return
            except Exception as exc:  # e.g. Sarvam "No credits available": stop cleanly, keep what finished
                if not stop.is_set():
                    hint = (" Your Sarvam credits look used up: check dashboard.sarvam.ai -> Billing."
                            if "audio" in str(exc) or "402" in str(exc) or "credit" in str(exc).lower() else "")
                    print(f"\nStopped at '{p['name']}': {type(exc).__name__}: {str(exc)[:160]}.{hint} "
                          "Results so far are saved.")
                stop.set()
                meta["incomplete"] = f"stopped at {p['name']} by {type(exc).__name__}: {str(exc)[:120]}"
                return
            results.append(r)
            save()
            bad = [k for k, v in r["checks"].items() if not v] + r["errors"]
            nums = [t["digits_ok"] for t in r["turns"] if t["digits_ok"] is not None]
            print(f"[{'PASS' if r['passed'] else 'FAIL'}] {r['name']:<30} lines={len(r['turns'])} "
                  f"numbers={sum(nums)}/{len(nums)} ({time.perf_counter() - t0:.0f}s)"
                  + (f"\n       {'; '.join(bad)[:300]}" if bad else ""), flush=True)

    await asyncio.gather(*(one(p) for p in personas for _ in range(max(1, args.repeat))))
    if used := getattr(agent_llm, "used", None):  # main+backup: how often the backup had to answer
        meta["backup_replies"] = f"{used['backup']} of {used['primary'] + used['backup']}"
        print(f"Backup LLM answered {meta['backup_replies']} agent requests")
    if results:
        print("\n" + json.dumps(save(), indent=2, ensure_ascii=False))
        print(f"Report: {report}")


if __name__ == "__main__":
    asyncio.run(main())
