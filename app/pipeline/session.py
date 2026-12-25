"""The real-time conversation engine.

Pipeline per caller turn:

    caller audio -> STT (streaming) -> end-of-turn detection -> LLM (streaming, tools)
                 -> sentence chunker -> TTS (streaming) -> caller

Key behaviours:
  * Barge-in: if the caller starts speaking while the agent is talking, the current
    response is cancelled and buffered playback is cleared immediately.
  * Low latency: speech starts as soon as the first sentence of the LLM reply is ready.
  * Multilingual: TTS language follows the script of each reply (English/Hindi/Telugu).
  * Metrics: end-of-speech -> first-audio latency is measured for every turn.
"""
from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import re
import time
from dataclasses import dataclass

from ..audio import pcm16_duration_ms
from ..background import spawn
from ..business import Business
from ..db import Database
from ..providers.base import LLMProvider, SilentTTS, STTEvent, STTProvider, TTSProvider, TTSStream
from ..tools.registry import TOOL_SCHEMAS, ToolContext, ToolExecutor
from .prompts import (
    END_CALL_TEXT,
    NO_FILLER_TOOLS,
    ControlNoteFilter,
    filler,
    greeting_segments,
    is_question,
    language_rule,
    outage_message,
    split_glued,
    strip_control_notes,
    system_prompt,
    voice_down_message,
)
from .text import SentenceChunker, detect_romanized, detect_script_language, looks_unfinished
from .trace import TurnTrace

log = logging.getLogger(__name__)

# A spoken one-time code: 4-8 digits, possibly said one by one ("4 5 6 7 8 9"). Phone numbers (10+ digits) don't match.
_CODE_RE = re.compile(r"(?<![\d])(?:\d[\s-]?){3,7}\d(?![\d])")


def redact_codes(text: str) -> str:
    """Hide a verification code before the transcript is stored (the model still sees it, to check it)."""
    return _CODE_RE.sub(lambda m: "[code]" if 4 <= sum(c.isdigit() for c in m.group()) <= 8 else m.group(), text)

# tool-result fields safe to write to server logs (status only, no patient details)
_LOGGABLE = {"booked", "issued", "cancelled", "rescheduled", "requested", "verified", "verification_required",
             "code_sent", "reason", "token_number", "appointment_id", "pending_confirmation", "error"}

MAX_TOOL_ROUNDS = 4

# English words Indian callers commonly use inside Hindi/Telugu speech; never a language switch.
_LOAN_WORDS = {
    "doctor", "dr", "appointment", "ok", "okay", "yes", "no", "sir", "madam", "please", "thanks", "thank",
    "you", "hello", "hi", "sorry", "time", "slot", "morning", "evening", "afternoon", "tomorrow", "today",
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday", "am", "pm", "book",
    "booking", "cancel", "number", "phone", "mobile", "name", "is", "the", "a", "to", "for", "with", "and",
    "garu", "ji", "haan", "ha", "na", "fine", "confirm", "done",
}


@dataclass
class SessionDeps:
    business: Business
    db: Database
    stt: STTProvider
    llm: LLMProvider
    tts: TTSProvider
    tools: ToolExecutor
    end_of_turn_delay_ms: int = 350
    incomplete_turn_delay_ms: int = 1200  # caller paused mid-sentence ("I want to book for...")
    max_call_seconds: int = 600
    summarise: bool = True  # write an AI summary of the call for the dashboard
    show_errors: bool = True  # include provider error details in events to the caller's browser (dev only)
    stt_call_language: bool = False  # True: tell speech-to-text the call's language instead of auto-detecting


_REQUIRED = {t["function"]["name"]: t["function"]["parameters"].get("required", []) for t in TOOL_SCHEMAS}


def _missing_args(tc) -> bool:
    """A tool call without its required arguments will only ask the caller a question: no 'one moment' filler."""
    return any(not (tc.arguments or {}).get(k) for k in _REQUIRED.get(tc.name, []))


class CallSession:
    def __init__(self, deps: SessionDeps, transport, ctx: ToolContext):
        self.romanized = False  # typed Hindi/Telugu in English letters: reply in the same style
        self._typing = False
        self._voice_down = False
        self.d = deps
        self.t = transport
        self.ctx = ctx
        self._base_prompt = system_prompt(deps.business, caller_phone=ctx.caller_phone)
        biz = deps.business
        names = " ".join([biz.name, biz.assistant_name] + [f"{p.name} {p.id} {p.specialty}" for p in biz.providers])
        self._ignore_words = set(re.findall(r"[^\W\d_]+", names.lower())) | _LOAN_WORDS
        self.messages: list[dict] = [
            {"role": "system", "content": self._base_prompt + language_rule(ctx.language)}
        ]
        self.stt_stream = None
        self._tasks: list[asyncio.Task] = []
        self._response: asyncio.Task | None = None
        self._turn_timer: asyncio.Task | None = None
        self._user_buf: list[str] = []
        self._turn_end_at: float | None = None
        self._playback_until = 0.0  # monotonic time when queued audio finishes playing
        self._latencies: list[float] = []
        self._first_audio_at = 0.0
        self.interruptions = 0
        self._resume_task: asyncio.Task | None = None
        self.closed = asyncio.Event()
        self._redacted: dict[str, str] = {}  # caller lines that held a one-time code -> their redacted form

    # ------------------------------------------------------------------ lifecycle
    async def start(self) -> None:
        try:
            hint = self.ctx.language if self.d.stt_call_language else None
            self.stt_stream = await self.d.stt.open(self.t.sample_rate, hint)
        except Exception as exc:
            raise RuntimeError(f"Could not connect to speech-to-text ({type(self.d.stt).__name__}): {exc}") from exc
        self._tasks.append(asyncio.create_task(self._stt_loop()))
        self._tasks.append(asyncio.create_task(self._watchdog()))
        # The web chat's patient already chose a language; a phone caller hasn't, so they hear every language.
        segments = greeting_segments(self.d.business, self.ctx.language,
                                     single=getattr(self.t, "channel", "") == "browser")
        text = " ".join(t for _, t in segments)
        self.messages.append({"role": "assistant", "content": text})
        await self.d.db.add_turn(self.ctx.call_id, "assistant", text, language=self.ctx.language)
        await self.t.send_event({"type": "assistant", "text": text, "final": True})
        self._response = asyncio.create_task(self._speak_segments(segments))

    async def feed_audio(self, pcm16: bytes) -> None:
        if self.stt_stream and not self.closed.is_set():
            await self.stt_stream.send_audio(pcm16)

    async def feed_text(self, text: str) -> None:
        """Typed input (browser demo): behaves like a finished spoken utterance."""
        await self._on_stt_event(STTEvent("speech_started"))
        self._typing = True
        try:
            await self._on_stt_event(STTEvent("final", text=text))
        finally:
            self._typing = False
        self._schedule_end_of_turn(delay_ms=0)

    async def close(self, status: str = "completed") -> None:
        if self.closed.is_set():
            return
        self.closed.set()
        current = asyncio.current_task()
        for task in [self._response, self._turn_timer, self._resume_task, *self._tasks]:
            if task and task is not current and not task.done():
                task.cancel()
        if self.stt_stream:
            await self.stt_stream.close()
        avg = sum(self._latencies) / len(self._latencies) if self._latencies else None
        if self.ctx.outcome == "transferred":
            status = "transferred"
        await self.d.db.finish_call(
            self.ctx.call_id, status=status, outcome=self.ctx.outcome or "info", language=self.ctx.language,
            avg_latency_ms=avg, turns_count=len(self._latencies), interruptions=self.interruptions,
        )
        try:
            await self._record_unfinished()
        except Exception:
            log.exception("[%s] could not record follow-up", self.ctx.call_id)
        if self.d.summarise:
            spawn(self._summarise(), name=f"summary-{self.ctx.call_id}")

    # ------------------------------------------------------------------ STT handling
    async def _stt_loop(self) -> None:
        try:
            async for ev in self.stt_stream.events():
                await self._on_stt_event(ev)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("STT loop crashed")

    @property
    def agent_busy(self) -> bool:
        responding = self._response is not None and not self._response.done()
        return responding or time.monotonic() < self._playback_until

    async def _on_stt_event(self, ev: STTEvent) -> None:
        if ev.kind == "speech_started":
            if self._turn_timer and not self._turn_timer.done():
                self._turn_timer.cancel()  # caller is still talking: keep collecting
            # Voice activity alone (a cough, a door, the agent's own voice from a speaker) is not an
            # interruption: we stop speaking only once the caller's words are recognised (below).
        elif ev.kind == "interim":
            await self.t.send_event({"type": "user", "text": " ".join(self._user_buf + [ev.text]), "final": False})
            if self.agent_busy and len(ev.text.split()) >= 2:
                await self._barge_in()
        elif ev.kind == "final":
            if self.agent_busy and ev.text.strip():
                await self._barge_in()
            self._user_buf.append(ev.text)
            self._maybe_switch_language(ev.text, ev.language)
            await self.t.send_event({"type": "user", "text": " ".join(self._user_buf), "final": False})
        elif ev.kind == "utterance_end":
            if self._user_buf:
                incomplete = looks_unfinished(" ".join(self._user_buf))
                self._schedule_end_of_turn(self.d.incomplete_turn_delay_ms if incomplete else None)
        elif ev.kind == "error":
            log.warning("STT error: %s", ev.text)
        elif ev.kind == "closed":
            await self._voice_unavailable(f"speech recognition stopped: {ev.text}")

    async def _voice_unavailable(self, reason: str) -> None:
        """Speech recognition or the voice is down. Never leave someone talking to a silent line."""
        if self._voice_down or self.closed.is_set():
            return
        self._voice_down = True
        log.warning("[%s] voice unavailable: %s", self.ctx.call_id, reason)
        if self.ctx.channel == "phone":
            # A phone caller can't type: apologise (if the voice still works), log a call-back and pass the
            # call to staff. Run it as its own task: it ends the session, which cancels this one.
            spawn(self._handle_outage("", RuntimeError(reason), []), name=f"voice-down-{self.ctx.call_id}")
        else:
            await self.t.send_event({"type": "voice_unavailable", "message": voice_down_message(self.ctx.language)})

    #: a language switch needs a real sentence, not a name / "ok" / "yes". Switching *to English*
    #: needs more evidence, because Indian callers say names and English words ("doctor",
    #: "appointment", "ok") inside Hindi/Telugu sentences and STT writes those in Latin letters.
    MIN_WORDS_TO_SWITCH = 3
    MIN_WORDS_TO_SWITCH_TO_ENGLISH = 5

    def _maybe_switch_language(self, text: str, detected: str | None) -> None:
        """Keep one call language; switch only when the caller clearly speaks another one.

        Speech-to-text guesses the language of every utterance separately, and short
        utterances (a name like "Raju", "okay", "haan") are often mislabelled. So we
        switch only when the utterance has enough words AND is written in that
        language's script.
        """
        if self._typing:
            # Typed chat: people often write Hindi/Telugu in English letters. Treat that as Hindi/Telugu (not
            # English) and answer in the same style; native script or a plain English sentence ends it.
            roman = detect_romanized(text)
            if roman and roman in self.d.business.languages:
                if roman != self.ctx.language or not self.romanized:
                    log.info("[%s] typed %s in English letters", self.ctx.call_id, roman)
                self.ctx.language, self.romanized = roman, True
                return
            if detect_script_language(text, self.ctx.language) != "en-IN":
                self.romanized = False
        lang = detected or detect_script_language(text, self.ctx.language)
        if lang == self.ctx.language or lang not in self.d.business.languages:
            return
        if detect_script_language(text, self.ctx.language) != lang:
            return
        # Count only "real" words: drop doctor / clinic names and common loan words.
        words = [w for w in re.findall(r"[^\W\d_]+", text.lower()) if w not in self._ignore_words]
        needed = self.MIN_WORDS_TO_SWITCH_TO_ENGLISH if lang == "en-IN" else self.MIN_WORDS_TO_SWITCH
        if len(words) < needed:
            return
        log.info("[%s] language switch %s -> %s", self.ctx.call_id, self.ctx.language, lang)
        self.ctx.language = lang
        self.romanized = False

    def _schedule_end_of_turn(self, delay_ms: int | None = None) -> None:
        if self._turn_timer and not self._turn_timer.done():
            self._turn_timer.cancel()
        self._turn_end_at = time.monotonic()
        delay = (self.d.end_of_turn_delay_ms if delay_ms is None else delay_ms) / 1000
        self._turn_timer = asyncio.create_task(self._end_of_turn(delay))

    async def _end_of_turn(self, delay: float) -> None:
        await asyncio.sleep(delay)
        text = " ".join(self._user_buf).strip()
        self._user_buf = []
        if not text:
            return
        await self.t.send_event({"type": "user", "text": text, "final": True})
        stored = redact_codes(text) if self.ctx.otp else text  # a code is only expected while one is pending
        if stored != text:  # the model needs the code to check it, but nothing written down may contain it
            self._redacted[text] = stored
        await self.d.db.add_turn(self.ctx.call_id, "user", stored, language=self.ctx.language)
        if self._response and not self._response.done():
            self._response.cancel()
        self._response = asyncio.create_task(self._respond(text))

    async def _barge_in(self) -> None:
        self.interruptions += 1
        if self._response and not self._response.done():
            self._response.cancel()
        self._playback_until = 0.0
        await self.t.clear_audio()
        await self.t.send_event({"type": "interrupted"})
        log.info("[%s] barge-in", self.ctx.call_id)
        if self._resume_task and not self._resume_task.done():
            self._resume_task.cancel()
        self._resume_task = asyncio.create_task(self._resume_if_silent())

    #: after an interruption, how long to wait for the caller's words before carrying on
    RESUME_AFTER_S = 3.0

    def _answer_pending(self) -> bool:
        """A tool ran but the caller never heard the answer (only a cut-off filler was spoken since)."""
        for m in reversed(self.messages):
            if m["role"] == "tool":
                return True
            interrupted = m["role"] == "assistant" and (m.get("content") or "").endswith("[interrupted by caller]")
            if not interrupted or m.get("tool_calls"):
                return False
        return False

    async def _resume_if_silent(self) -> None:
        """An interruption with no words after it (noise, echo) must not leave the caller in silence,
        above all when a tool already ran (e.g. the booking is made) but its answer wasn't spoken yet."""
        await asyncio.sleep(self.RESUME_AFTER_S)
        if self.closed.is_set() or self._user_buf or (self._response and not self._response.done()):
            return
        if self._turn_timer and not self._turn_timer.done():
            return
        if self._answer_pending():
            log.info("[%s] interruption without words: finishing the answer", self.ctx.call_id)
            self._response = asyncio.create_task(self._respond(None))
        else:
            await self.t.send_event({"type": "listening"})

    # ------------------------------------------------------------------ response
    async def _play(self, tts: TTSStream, first_audio: asyncio.Event) -> None:
        async for pcm in tts.audio():
            now = time.monotonic()
            if not first_audio.is_set():
                self._first_audio_at = now
                first_audio.set()
            self._playback_until = max(self._playback_until, now) + pcm16_duration_ms(pcm, self.t.sample_rate) / 1000
            await self.t.send_audio(pcm)

    async def _speak_segments(self, segments: list[tuple[str, str]]) -> None:
        """Speak each (language, text) piece with a voice for that language (e.g. a multilingual greeting)."""
        for lang, text in segments:
            try:
                tts = await self.d.tts.open(lang, self.t.sample_rate)
            except Exception as exc:
                await self._voice_unavailable(f"voice could not start: {exc}")
                return
            player = asyncio.create_task(self._play(tts, asyncio.Event()))
            try:
                await tts.send_text(text)
                await tts.finish()
                await player
            except Exception as exc:  # the greeting text is already on screen; just no audio
                log.warning("voice failed during the greeting: %s", exc)
                player.cancel()
                await self._voice_unavailable(f"voice failed: {exc}")
                return
            finally:
                await tts.close()
            if getattr(self.d.tts, "unavailable_reason", None) or isinstance(tts, SilentTTS):
                await self._voice_unavailable(f"voice paused: {getattr(self.d.tts, 'unavailable_reason', '') or 'no audio'}")
                return

    async def _respond(self, user_text: str | None) -> None:
        t0 = self._turn_end_at or time.monotonic()
        trace = TurnTrace(t0)
        self._repair_history()
        # Tell the model the reply language in its instructions (not in the caller's message,
        # where models sometimes repeat it out loud).
        self.messages[0]["content"] = self._base_prompt + language_rule(self.ctx.language, self.romanized)
        if user_text is not None:  # None = carry on after an interruption without words
            self.messages.append({"role": "user", "content": user_text})
            self.ctx.last_user_text = user_text
        chunker = SentenceChunker()
        notes = ControlNoteFilter()
        tts: TTSStream | None = None
        player: asyncio.Task | None = None
        first_audio = asyncio.Event()
        spoken: list[str] = []
        # Connect to TTS while the LLM is thinking, so the first sentence isn't delayed by the handshake.
        call_lang = self.ctx.language
        warm_tts: asyncio.Task | None = asyncio.create_task(self.d.tts.open(call_lang, self.t.sample_rate))

        asked = False  # the reply has asked the caller something: stop there and wait for the answer

        async def speak(text: str) -> None:
            # One question, then stop. Weaker models sometimes carry on and answer for the caller
            # ("Shall I book it? Great, it's booked. Goodbye.") — that must never reach the caller.
            nonlocal asked
            for piece in split_glued(text):
                if asked:
                    return
                await speak_one(piece)
                if is_question(piece):
                    asked = True

        async def speak_one(sentence: str) -> None:
            nonlocal tts, player, warm_tts
            sentence = strip_control_notes(sentence)
            if not sentence:
                return
            if tts is None:
                lang = detect_script_language(sentence, call_lang)
                try:
                    if warm_tts is not None and lang == call_lang:
                        tts, warm_tts = await warm_tts, None
                    else:
                        tts = await self.d.tts.open(lang, self.t.sample_rate)
                except Exception as exc:  # voice service down: still send the reply as text
                    log.warning("[%s] voice unavailable, replying in text: %s", self.ctx.call_id, exc)
                    tts = SilentTTS()
                player = asyncio.create_task(self._play(tts, first_audio))
            spoken.append(sentence)
            trace.mark("first_text")
            await self.t.send_event({"type": "assistant", "text": " ".join(spoken), "final": False})
            try:
                await tts.send_text(sentence + " ")
            except Exception as exc:
                log.warning("[%s] voice failed mid-reply, continuing in text: %s", self.ctx.call_id, exc)

        try:
            for _ in range(MAX_TOOL_ROUNDS):
                text_parts: list[str] = []
                tool_calls = []
                round_start = len(spoken)
                llm_round = trace.llm_start()
                async for chunk in self.d.llm.stream(self.messages, TOOL_SCHEMAS):
                    llm_round.setdefault("first_token", trace.ms())
                    if chunk.text:
                        text_parts.append(chunk.text)
                        for sentence in chunker.push(notes.push(chunk.text)):
                            await speak(sentence)
                    if chunk.tool_calls:
                        tool_calls.extend(chunk.tool_calls)
                    if asked:
                        break  # don't wait for (or act on) whatever the model planned after its question
                tail = notes.flush()
                for sentence in chunker.push(tail) if tail else []:
                    await speak(sentence)
                rest = chunker.flush()
                if rest:
                    await speak(rest)

                llm_round["end"] = trace.ms()
                content = strip_control_notes("".join(text_parts)) or None
                if asked:
                    # Keep history true to what the caller heard, and run no tools until they answer.
                    if tool_calls:
                        log.info("[%s] dropped %s: asked the caller first", self.ctx.call_id, [tc.name for tc in tool_calls])
                    tool_calls = []
                    content = " ".join(spoken[round_start:]) or None
                if tool_calls and not spoken and not all(tc.name in NO_FILLER_TOOLS or _missing_args(tc) for tc in tool_calls):
                    # Nothing said yet and a tool is about to run: fill the silence immediately.
                    content = filler(self.ctx.language, self.romanized)
                    await speak(content)
                assistant_msg: dict = {"role": "assistant", "content": content}
                if tool_calls:
                    assistant_msg["tool_calls"] = [
                        {**tc.extra, "id": tc.id, "type": "function",
                         "function": {"name": tc.name, "arguments": json.dumps(tc.arguments, ensure_ascii=False)}}
                        for tc in tool_calls
                    ]
                self.messages.append(assistant_msg)
                if not tool_calls:
                    raw = "".join(text_parts)
                    if spoken and not asked and not self.ctx.pending_action and END_CALL_TEXT.search(raw):
                        # The model said goodbye and wrote end_call as text instead of calling it: honour it,
                        # so the caller isn't left on an open line (and doesn't get a second "goodbye").
                        log.info("[%s] end_call written as text; ending the call", self.ctx.call_id)
                        self.ctx.pending_action = "hangup"
                        self.ctx.outcome = self.ctx.outcome or "info"
                    break

                for tc in tool_calls:
                    started = time.monotonic()
                    result = await self.d.tools.run(self.ctx, tc.name, tc.arguments)
                    trace.tool(tc.name, started)
                    # Record the result first: an interruption during the awaits below must not lose it
                    # (the booking is real even if the caller cut in while it was being announced).
                    self.messages.append({"role": "tool", "tool_call_id": tc.id,
                                          "content": json.dumps(result, ensure_ascii=False, default=str)})
                    # status only: names, numbers and symptoms stay out of server logs (they're in the database)
                    status = {k: v for k, v in result.items() if k in _LOGGABLE} if isinstance(result, dict) else {}
                    log.info("[%s] tool %s -> %s", self.ctx.call_id, tc.name, status)
                    await self.t.send_event({"type": "tool", "name": tc.name, "args": tc.arguments, "result": result})
                    args = ({**tc.arguments, "code": "[code]"} if tc.name == "verify_phone_code"
                            and isinstance(tc.arguments, dict) else tc.arguments)
                    await self.d.db.add_turn(self.ctx.call_id, "tool", f"{tc.name}", meta={"args": args,
                                                                                         "result": result})
                if self.ctx.pending_action and spoken:
                    break  # goodbye / "connecting you" already said: another round would say it twice

            trace.mark("reply_ready")
            if tts is not None:
                with contextlib.suppress(Exception):
                    await tts.finish()
                # Wait for the first audio so latency is measured, then let playback stream out.
                # Stop waiting early if the voice stream ended without audio (voice service down).
                got_audio = asyncio.create_task(first_audio.wait())
                await asyncio.wait({got_audio, player} if player else {got_audio}, timeout=10,
                                   return_when=asyncio.FIRST_COMPLETED)
                got_audio.cancel()
                latency_ms = (self._first_audio_at - t0) * 1000 if first_audio.is_set() else None
                if first_audio.is_set():
                    trace.mark("first_audio", self._first_audio_at)
                if latency_ms is not None:
                    self._latencies.append(latency_ms)
                    await self.t.send_event({"type": "metrics", "latency_ms": round(latency_ms)})
                if player:
                    await player
            else:
                latency_ms = None

            reply = " ".join(spoken)
            if reply:
                await self.t.send_event({"type": "assistant", "text": reply, "final": True})
                timing = trace.as_dict()
                await self.d.db.add_turn(self.ctx.call_id, "assistant", reply, language=self.ctx.language,
                                         latency_ms=latency_ms, meta={"timing": timing})
                log.info("[%s] turn_timing %s", self.ctx.call_id, json.dumps(timing, separators=(",", ":")))
            if getattr(self.d.tts, "unavailable_reason", None) or isinstance(tts, SilentTTS):
                await self._voice_unavailable(f"voice paused: {getattr(self.d.tts, 'unavailable_reason', '') or 'TTS failed'}")
            await self._run_pending_action()
        except asyncio.CancelledError:
            # Barge-in: remember what was actually said so the LLM has the right context.
            if spoken:
                self.messages.append({"role": "assistant", "content": " ".join(spoken) + " [interrupted by caller]"})
                await self.d.db.add_turn(self.ctx.call_id, "assistant", " ".join(spoken),
                                         language=self.ctx.language,
                                         meta={"interrupted": True, "timing": trace.as_dict()})
            raise
        except Exception as exc:  # provider outage etc.: never leave the caller in silence
            log.exception("[%s] response failed", self.ctx.call_id)
            await self.t.send_event({"type": "error", "message": f"{type(exc).__name__}: {exc}" if self.d.show_errors
                                     else "The assistant had a problem."})
            await self._handle_outage(user_text, exc, spoken)
        finally:
            if player and not player.done():
                player.cancel()
            if tts is not None:
                await tts.close()
            if warm_tts is not None:  # pre-opened but never used (e.g. reply in another language)
                warm_tts.cancel()
                with contextlib.suppress(BaseException):
                    await (await warm_tts).close()

    def _repair_history(self) -> None:
        """Make sure every assistant tool call has a tool result (a barge-in can cut a round short)."""
        answered = {m.get("tool_call_id") for m in self.messages if m["role"] == "tool"}
        repaired: list[dict] = []
        for msg in self.messages:
            repaired.append(msg)
            for tc in msg.get("tool_calls") or []:
                if tc["id"] not in answered:
                    repaired.append({"role": "tool", "tool_call_id": tc["id"],
                                     "content": json.dumps({"error": "interrupted by caller"})})
        # tool results must directly follow their assistant message: rebuild order
        ordered: list[dict] = []
        pending_tools = {m["tool_call_id"]: m for m in repaired if m["role"] == "tool"}
        for msg in repaired:
            if msg["role"] == "tool":
                continue
            ordered.append(msg)
            for tc in msg.get("tool_calls") or []:
                ordered.append(pending_tools[tc["id"]])
        self.messages = ordered

    #: business-relevant tools: if the caller used them but the call ended without a result, staff should follow up
    TASK_TOOLS = {"check_availability", "book_appointment", "reschedule_appointment", "find_appointments",
                  "cancel_appointment", "get_opd_token", "find_doctor"}
    #: outcomes that mean the caller's request was handled
    DONE_OUTCOMES = {"booked", "token", "cancelled", "callback"}

    async def _handle_outage(self, user_text: str, exc: Exception, spoken: list[str]) -> None:
        """The AI (LLM/TTS) failed: apologise with a fixed message, log a follow-up, and hand over to staff."""
        can_transfer = self.ctx.channel == "phone" and bool(self.d.business.handoff_number)
        message = outage_message(self.ctx.language, "transfer" if can_transfer else "callback")
        await self.d.tools.add_follow_up(
            "outage", f"AI failed mid-call ({type(exc).__name__}). Caller's last words: {(user_text or '')[:300]}",
            call_id=self.ctx.call_id, phone=self.ctx.caller_phone)
        await self.t.send_event({"type": "assistant", "text": message, "final": True})
        await self.d.db.add_turn(self.ctx.call_id, "assistant", message, language=self.ctx.language,
                                 meta={"fallback": True})
        try:  # the voice service may be what failed: then the caller only gets the transfer
            tts = await self.d.tts.open(self.ctx.language, self.t.sample_rate)
            first = asyncio.Event()
            player = asyncio.create_task(self._play(tts, first))
            await tts.send_text(message)
            await tts.finish()
            await asyncio.wait_for(player, timeout=15)
            await tts.close()
        except Exception:
            log.warning("[%s] fallback message could not be spoken", self.ctx.call_id)
        self.ctx.outcome = self.ctx.outcome or ("transferred" if can_transfer else "callback")
        self.ctx.pending_action = "transfer" if can_transfer else "hangup"
        await self._run_pending_action()

    async def _record_unfinished(self) -> None:
        """A call that ended before the caller's request was done goes on the staff follow-up list."""
        if self.ctx.outcome in self.DONE_OUTCOMES or self.ctx.outcome == "transferred":
            return
        used = self.ctx.tools_used & self.TASK_TOOLS
        if not used:
            return
        asked = [self._redacted.get(m["content"], m["content"]) for m in self.messages
                 if m["role"] == "user" and m.get("content")]
        await self.d.tools.add_follow_up(
            "abandoned", "Call ended before the request was completed. Caller said: " + " | ".join(asked)[-600:],
            call_id=self.ctx.call_id, phone=self.ctx.caller_phone)

    async def _run_pending_action(self) -> None:
        action = self.ctx.pending_action
        if not action:
            return
        self.ctx.pending_action = None
        # Let the goodbye / "connecting you" sentence finish playing first.
        await asyncio.sleep(max(0.0, self._playback_until - time.monotonic()) + 0.3)
        if action == "transfer":
            await self.t.send_event({"type": "transfer", "number": self.d.business.handoff_number})
            await self.t.transfer(self.d.business.handoff_number)
        elif action == "hangup":
            await self.t.send_event({"type": "hangup"})
            await self.t.hangup()
        await self.close()

    # ------------------------------------------------------------------ housekeeping
    async def _watchdog(self) -> None:
        await asyncio.sleep(self.d.max_call_seconds)
        log.info("[%s] max call duration reached", self.ctx.call_id)
        await self.t.hangup()
        await self.close(status="completed")

    async def _summarise(self) -> None:
        convo = [m for m in self.messages[1:] if m["role"] in ("user", "assistant") and m.get("content")]
        if len(convo) < 2:
            return
        transcript = "\n".join(f"{m['role']}: {self._redacted.get(m['content'], m['content'])}" for m in convo)
        try:
            summary = await self.d.llm.complete([
                {"role": "system", "content": "Summarise this receptionist phone call in one English sentence "
                                              "for the business owner (who called, what they wanted, outcome)."},
                {"role": "user", "content": transcript[-6000:]},
            ])
            await self.d.db.update_call(self.ctx.call_id, summary=summary.strip())
        except Exception as exc:
            log.warning("Summary failed: %s", exc)
