"""A backup LLM: if the main provider is rate-limited or down, the same request goes to a second one.

Free tiers run out mid-call (the audio evals hit Gemini's 15 requests/min with two calls at once). Without a
backup the agent says sorry and the call becomes a follow-up; with one, the caller doesn't notice.

Rules:
- Switch only if the main provider fails BEFORE it has said anything; a reply can't change voices halfway.
- After a rate limit, keep using the backup for a while (the cooldown) instead of hitting the limit again
  on every turn and making each caller wait.
- Gemini attaches "thought signatures" to tool calls and wants them back; other providers don't know them,
  so they are stripped for the backup. If Gemini then rejects a history with the backup's tool calls in it,
  that request goes to the backup too.
"""
from __future__ import annotations

import copy
import logging
import time
from collections.abc import AsyncIterator

from openai import APIConnectionError, APITimeoutError, BadRequestError, InternalServerError, RateLimitError

from .base import LLMChunk, LLMProvider
from .llm_openai import _retry_after

log = logging.getLogger(__name__)

SWITCH_ON = (RateLimitError, APIConnectionError, APITimeoutError, InternalServerError)


def _for_backup(messages: list[dict]) -> list[dict]:
    """Drop provider-specific fields (Gemini's extra_content) from earlier tool calls."""
    out = copy.deepcopy(messages)
    for m in out:
        for tc in m.get("tool_calls") or []:
            tc.pop("extra_content", None)
    return out


class FallbackLLM(LLMProvider):
    def __init__(self, primary: LLMProvider, backup: LLMProvider, cooldown_s: float = 60.0,
                 primary_name: str = "primary", backup_name: str = "backup"):
        self.primary, self.backup = primary, backup
        self.cooldown_s = cooldown_s
        self.primary_name, self.backup_name = primary_name, backup_name
        self._primary_off_until = 0.0
        self.used = {"primary": 0, "backup": 0}  # how many requests each one answered (evals report this)

    async def stream(self, messages: list[dict], tools: list[dict]) -> AsyncIterator[LLMChunk]:
        if time.monotonic() >= self._primary_off_until:
            started = False
            try:
                async for chunk in self.primary.stream(messages, tools):
                    started = True
                    yield chunk
                self.used["primary"] += 1
                return
            except SWITCH_ON + (BadRequestError,) as exc:
                if started or (isinstance(exc, BadRequestError) and "signature" not in str(exc).lower()):
                    raise
                if isinstance(exc, RateLimitError):
                    self._primary_off_until = time.monotonic() + min(self.cooldown_s, _retry_after(exc) or self.cooldown_s)
                log.warning("%s failed (%s): this reply goes to %s", self.primary_name, type(exc).__name__,
                            self.backup_name)
        async for chunk in self.backup.stream(_for_backup(messages), tools):
            yield chunk
        self.used["backup"] += 1
