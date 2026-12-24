"""The audio caller eval harness (evals/audio_caller.py), offline: fake voice, fake 'ear', scripted LLMs.

The real run needs Sarvam and an LLM; these tests check the parts that must be right for its numbers to
mean anything: the phone-line simulation, noise level, digit matching, real-time streaming, waiting for
replies, splitting/silence detection and the database checks.
"""
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

import numpy as np

from app.providers.base import LLMChunk, LLMProvider, STTEvent, STTProvider, STTStream
from evals import audio_caller as ac
from evals.simulate import day_values

from .fakes import FakeLLM, text, tool

RATE = ac.SOURCE_RATE


def tone(freq: float, ms: int, amp: float = 8000, rate: int = RATE) -> bytes:
    t = np.arange(rate * ms // 1000) / rate
    return (amp * np.sin(2 * np.pi * freq * t)).astype("<i2").tobytes()


def rms(pcm: bytes) -> float:
    x = np.frombuffer(pcm, dtype="<i2").astype(np.float32)
    return float(np.sqrt(np.mean(x ** 2)))


# ------------------------------------------------------------------ said vs heard
def test_digits_in_any_script_or_words():
    assert ac.digits("my number is 9 0 0 0 0 2 2 3 3 4") == "9000022334"
    assert ac.digits("నా నంబర్ ౯౦౦౦౦") == "90000"  # Telugu numerals
    assert ac.digits("नंबर ९८४८") == "9848"  # Devanagari numerals
    assert ac.digits("nine zero, oh one") == "9001"
    assert ac.digits("తొమ్మిది సున్నా ఎనిమిది") == "908"
    assert ac.digits("नौ शून्य आठ") == "908"
    assert ac.digits("Monday morning please") == ""


def test_character_error_rate():
    assert ac.cer("Book Dr. Rao, Monday.", "book dr rao monday") == 0.0
    assert 0 < ac.cer("venkata ramana", "venkat raman") < 0.3
    assert ac.cer("hello", "") == 1.0
    assert ac.cer("", "") == 0.0


# ------------------------------------------------------------------ phone line
def test_phone_line_is_8khz_band_limited():
    speech_band, _ = ac.to_line(tone(1000, 500), "phone")
    hum, rate = ac.to_line(tone(100, 500), "phone")
    hiss, _ = ac.to_line(tone(6000, 500), "phone")
    assert rate == 8000 and len(speech_band) == 2 * 4000  # 0.5 s at 8 kHz
    assert rms(speech_band) > 4000  # 1 kHz passes (mu-law keeps it close)
    assert rms(hum) < 0.3 * rms(speech_band) and rms(hiss) < 0.3 * rms(speech_band)
    clean, rate = ac.to_line(tone(1000, 100), "browser")
    assert rate == RATE and clean == tone(1000, 100)


def test_noise_matches_the_requested_snr():
    speech = tone(1000, 1000, amp=6000)
    n = ac.Noise(10, 8000)
    n.calibrate(speech)
    noise = n.take(8000 * 2)
    snr = 20 * np.log10(rms(speech) / float(np.sqrt(np.mean(noise ** 2))))
    assert abs(snr - 10) < 1.5
    assert not ac.Noise(None, 8000).take(10).any()  # off by default


# ------------------------------------------------------------------ a whole call with fakes
class FakeVoice:
    """'Speaks' a line as a 1 kHz tone (length grows with the text) and remembers what it said."""

    def __init__(self):
        self.said: list[str] = []
        self.voice_id = "fake"

    async def speak(self, line: str, language: str) -> bytes:
        self.said.append(line)
        return tone(1000, 300 + 10 * len(line))


class EarStream(STTStream):
    """Hears a 'line' as voiced frames followed by silence, and transcribes it as the text that was said."""

    def __init__(self, voice: FakeVoice, mishear):
        self.voice, self.mishear = voice, mishear
        self.q: asyncio.Queue = asyncio.Queue()
        self.voiced, self.quiet, self.heard = False, 0, 0

    async def send_audio(self, pcm16: bytes) -> None:
        loud = rms(pcm16) > 1500
        if loud and not self.voiced:
            self.voiced = True
            await self.q.put(STTEvent("speech_started"))
        if self.voiced and not loud:
            self.quiet += 1
            if self.quiet >= 5:  # 100 ms of silence ends the utterance
                said = self.voice.said[self.heard]
                self.heard += 1
                self.voiced, self.quiet = False, 0
                await self.q.put(STTEvent("final", self.mishear(said)))
                await self.q.put(STTEvent("utterance_end"))
        elif loud:
            self.quiet = 0

    async def events(self) -> AsyncIterator[STTEvent]:
        while (ev := await self.q.get()) is not None:
            yield ev

    async def close(self) -> None:
        await self.q.put(None)


class Ear(STTProvider):
    def __init__(self, voice: FakeVoice, mishear=lambda s: s):
        self.voice, self.mishear = voice, mishear

    async def open(self, sample_rate: int, language: str | None = None) -> STTStream:
        return EarStream(self.voice, self.mishear)


class ScriptedCaller(LLMProvider):
    def __init__(self, lines: list[str]):
        self.lines = list(lines)

    async def stream(self, messages, tools) -> AsyncIterator[LLMChunk]:
        yield LLMChunk(text=self.lines.pop(0) if self.lines else "Thank you, bye. [END]")


PERSONA = {"name": "fake_booking", "language": "en-IN", "caller_unknown": True,
           "persona": "Ravi", "goal": "book",
           "expect": {"outcome": "booked", "active_bookings": 1,
                      "final_booking": {"day": "next_monday", "provider_id": "dr-rao", "phone": "+919000022334",
                                        "name_any": ["ravi"]}}}


def rig(settings, business, mishear=lambda s: s, line="phone", agent=None) -> ac.Rig:
    monday = day_values(business)["next_monday"].isoformat()
    voice = FakeVoice()
    agent = agent or FakeLLM([
        tool("book_appointment", patient_name="Ravi Kumar", date=monday, time="10:00", provider_id="dr-rao",
             phone="+919000022334"),
        text("Booked for Monday at ten."),
        text("You're welcome, goodbye."),
    ])
    caller = ScriptedCaller(["My name is Ravi Kumar, number 9 0 0 0 0 2 2 3 3 4, Monday ten AM with Dr Rao.",
                             "Thank you, bye. [END]"])
    return ac.Rig(settings=settings, stt=Ear(voice, mishear), agent_llm=agent, caller_llm=caller, voice=voice,
                  line=line, speed=10, end_of_turn_delay_ms=10)


async def test_call_books_and_reports_what_was_heard(settings, business):
    r = await ac.call(PERSONA, rig(settings, business), max_turns=4)
    assert r["passed"], r["checks"]
    assert r["ended_by"] == "caller" and r["booking"]["phone"] == "+919000022334"
    first = r["turns"][0]
    assert first["heard"] == first["said"] and first["digits_ok"] is True and first["cer"] == 0
    assert first["reply"] == "One moment, please. Booked for Monday at ten."
    assert first["reply_ms"] is not None and first["answer_ms"] > first["reply_ms"]  # filler first, then the answer
    assert first["hear_ms"] is not None and first["think_ms"] is not None
    assert abs(first["hear_ms"] + first["think_ms"] - first["reply_ms"]) <= 5  # the two parts add up
    assert not first["split"] and not first["agent_silent"]


async def test_misheard_number_is_reported(settings, business):
    mishear = lambda s: s.replace("3 3 4", "3 3 9")  # noqa: E731  STT gets the last digit wrong
    r = await ac.call(PERSONA, rig(settings, business, mishear=mishear, line="browser"), max_turns=4)
    first = r["turns"][0]
    assert first["digits_ok"] is False and first["digits_heard"] == "9000022339"
    assert r["line"] == "browser"


async def test_silent_agent_is_counted(settings, business):
    silent = FakeLLM([text(""), text(""), text("")])
    r = await ac.call({**PERSONA, "expect": {}}, rig(settings, business, agent=silent), max_turns=2)
    assert r["turns"][0]["agent_silent"] is True and r["turns"][0]["reply_ms"] is None


def test_report_summary(tmp_path):
    turn = {"said": "9 0 0", "heard": "9 0 0", "reply": "ok", "reply_ms": 900, "speech_ms": 1000, "cer": 0.0,
            "digits_said": "900", "digits_heard": "900", "digits_ok": True, "split": False, "agent_silent": False}
    bad = {**turn, "heard": "9 0 8", "digits_heard": "908", "digits_ok": False, "cer": 0.2, "reply_ms": 2100,
           "split": True}
    results = [{"name": "a", "language": "te-IN", "line": "phone", "noise_db": None, "passed": True, "checks": {},
                "errors": [], "turns": [turn, bad], "booking": None}]
    path = tmp_path / "r.md"
    s = ac.write_report(results, {"date": "d", "line": "phone", "noise": "off", "agent_model": "m",
                                  "voice": "v", "stt": "s"}, path)
    assert s["numbers_heard_exactly"] == "1/2" and s["split_lines"] == 1 and s["median_reply_ms"] == 1500
    assert "✗ 908" in path.read_text(encoding="utf-8")


# ------------------------------------------------------------------ fixes found by the first audio runs
def test_only_phone_numbers_are_scored():
    date_line = ac.Turn(said="Monday twenty eight, 5 pm", heard=["Monday 28, 5 PM"]).as_dict()
    assert date_line["digits_ok"] is None  # dates/times aren't scored as digit errors
    corrected = ac.Turn(said="9 0 0 0 0 6 6 7 7 1, no, last one is 8: 9 0 0 0 0 6 6 7 7 8",
                        heard=["900006 6771 no last one is 1 9000066778"]).as_dict()
    assert corrected["digits_ok"] is True and corrected["digits_said"] == "9000066778"


async def test_caller_does_not_hang_up_on_a_question(settings, business):
    monday = day_values(business)["next_monday"].isoformat()
    agent = FakeLLM([
        text("Ravi Kumar, Monday at ten with Dr Rao. Shall I book it?"),
        tool("book_appointment", patient_name="Ravi Kumar", date=monday, time="10:00", provider_id="dr-rao",
             phone="+919000022334"),
        text("Booked, Ravi Kumar, Monday at ten. Goodbye."),
    ])
    r0 = rig(settings, business, agent=agent)
    # the caller wants to end after its first line, but the agent asks a question: it must answer
    r0.caller_llm = ScriptedCaller(["Ravi Kumar, 9 0 0 0 0 2 2 3 3 4, Monday ten with Dr Rao. [END]", "Yes. [END]"])
    r = await ac.call(PERSONA, r0, max_turns=4)
    assert len(r["turns"]) == 2 and r["passed"], r["checks"]


def test_strict_name_check_catches_a_wrong_surname():
    assert ac._norm("Harsha Vardhan").find(ac._norm("harsha vardhan")) == 0
    assert ac._norm("harshavardhan") not in ac._norm("Harsha Vatsa")


def test_persona_files_parse():
    """A broken YAML file only shows up when someone starts a (paid, slow) run: catch it here."""
    import yaml

    for name in ("audio_personas.yaml", "personas.yaml", "scenarios.yaml"):
        data = yaml.safe_load(open(ac.HERE / name, encoding="utf-8"))
        assert isinstance(data, list) and data, name
    for p in yaml.safe_load(open(ac.HERE / "audio_personas.yaml", encoding="utf-8")):
        assert {"name", "language", "persona", "goal", "expect"} <= p.keys(), p.get("name")
