"""The backup LLM (app/providers/fallback.py): a rate-limited or broken main LLM must not silence the call."""
from __future__ import annotations

from collections.abc import AsyncIterator

import httpx
import pytest
from openai import BadRequestError, RateLimitError

from app.providers import build_llm
from app.providers.base import LLMChunk, LLMProvider
from app.providers.fallback import FallbackLLM
from app.providers.llm_openai import OpenAILLM


def _resp(code: int) -> httpx.Response:
    return httpx.Response(code, request=httpx.Request("POST", "https://llm.test/v1/chat/completions"))


class Scripted(LLMProvider):
    """Yields `text`, or raises `exc` (optionally after the first chunk). Records the messages it got."""

    def __init__(self, text: str = "", exc: Exception | None = None, fail_after_first: bool = False):
        self.text, self.exc, self.fail_after_first = text, exc, fail_after_first
        self.seen: list[list[dict]] = []

    async def stream(self, messages, tools) -> AsyncIterator[LLMChunk]:
        self.seen.append(messages)
        if self.exc and not self.fail_after_first:
            raise self.exc
        yield LLMChunk(text=self.text or "partial")
        if self.exc:
            raise self.exc


async def collect(llm: LLMProvider, messages=None) -> str:
    return "".join([c.text async for c in llm.stream(messages or [{"role": "user", "content": "hi"}], [])])


async def test_rate_limit_switches_to_backup_and_cools_down():
    limited = RateLimitError("429 quota, retry in 30s", response=_resp(429), body=None)
    main, backup = Scripted(exc=limited), Scripted("from backup")
    llm = FallbackLLM(main, backup)
    assert await collect(llm) == "from backup"
    assert await collect(llm) == "from backup"
    assert len(main.seen) == 1  # during the cooldown the main LLM isn't asked again (no extra wait per turn)
    assert llm.used == {"primary": 0, "backup": 2}


async def test_main_llm_is_used_when_healthy():
    llm = FallbackLLM(Scripted("from main"), Scripted("from backup"))
    assert await collect(llm) == "from main" and llm.used == {"primary": 1, "backup": 0}


async def test_no_switch_once_the_reply_has_started():
    limited = RateLimitError("429", response=_resp(429), body=None)
    llm = FallbackLLM(Scripted(exc=limited, fail_after_first=True), Scripted("from backup"))
    with pytest.raises(RateLimitError):
        await collect(llm)  # half a reply from one voice and half from another would be worse


async def test_backup_gets_history_without_gemini_signatures():
    limited = RateLimitError("429", response=_resp(429), body=None)
    backup = Scripted("ok")
    history = [{"role": "assistant", "content": None, "tool_calls": [
        {"id": "c1", "type": "function", "function": {"name": "check_availability", "arguments": "{}"},
         "extra_content": {"google": {"thought_signature": "abc"}}}]}]
    await collect(FallbackLLM(Scripted(exc=limited), backup), history)
    assert "extra_content" not in backup.seen[0][0]["tool_calls"][0]
    assert "extra_content" in history[0]["tool_calls"][0]  # the session's own history is untouched


async def test_bad_request_only_switches_for_signature_errors():
    sig = BadRequestError("Function call is missing a thought_signature", response=_resp(400), body=None)
    assert await collect(FallbackLLM(Scripted(exc=sig), Scripted("from backup"))) == "from backup"
    other = BadRequestError("invalid tool schema", response=_resp(400), body=None)
    with pytest.raises(BadRequestError):
        await collect(FallbackLLM(Scripted(exc=other), Scripted("from backup")))  # a real bug must surface


def test_backup_is_built_only_with_a_key_and_not_off(settings):
    assert isinstance(build_llm(settings), OpenAILLM)  # no key: plain LLM, 3 retries as before
    assert build_llm(settings).max_retries == 3
    with_key = settings.model_copy(update={"cerebras_api_key": "csk-test"})
    llm = build_llm(with_key)
    assert isinstance(llm, FallbackLLM) and llm.primary.max_retries == 0  # switch at once, don't wait
    assert isinstance(build_llm(with_key, fallback=False), OpenAILLM)
    assert isinstance(build_llm(with_key.model_copy(update={"llm_fallback": "off"})), OpenAILLM)
