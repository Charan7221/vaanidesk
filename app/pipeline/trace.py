"""Per-turn timing: where the caller's wait goes (end of turn → LLM → tools → first audio).

Every assistant turn stores its trace in ``Turn.meta["timing"]`` (milliseconds from the moment the
caller stopped speaking). The dashboard draws it as a timeline and aggregates p50/p90 per stage, and one
``turn_timing`` log line per turn (no patient data) can be shipped to any log/trace tool.
"""
from __future__ import annotations

import statistics
import time
from typing import Any


class TurnTrace:
    def __init__(self, t0: float | None = None):
        self.t0 = t0 if t0 is not None else time.monotonic()
        self.marks: dict[str, int] = {}
        self.llm_rounds: list[dict[str, int]] = []
        self.tools: list[dict[str, Any]] = []

    def ms(self, t: float | None = None) -> int:
        return round(((t if t is not None else time.monotonic()) - self.t0) * 1000)

    def mark(self, name: str, t: float | None = None) -> None:
        self.marks.setdefault(name, self.ms(t))  # first occurrence wins

    def llm_start(self) -> dict[str, int]:
        r = {"start": self.ms()}
        self.llm_rounds.append(r)
        return r

    def tool(self, name: str, started: float) -> None:
        self.tools.append({"name": name, "start": self.ms(started), "ms": round((time.monotonic() - started) * 1000)})

    def as_dict(self) -> dict[str, Any]:
        return {**self.marks, "llm_rounds": self.llm_rounds, "tools": self.tools}


def stages(timing: dict) -> dict[str, int]:
    """Split one turn's wait into stages (ms). Missing data -> stage left out."""
    out: dict[str, int] = {}
    rounds = timing.get("llm_rounds") or []
    if rounds:
        out["end_of_turn"] = rounds[0]["start"]
        if "first_token" in rounds[0]:
            out["llm_first_token"] = rounds[0]["first_token"] - rounds[0]["start"]
    tools = timing.get("tools") or []
    if tools:
        out["tools"] = sum(t["ms"] for t in tools)
    if "first_text" in timing and "first_audio" in timing:
        out["voice"] = timing["first_audio"] - timing["first_text"]
    if "first_audio" in timing:
        out["first_audio"] = timing["first_audio"]
    return out


def percentiles(values: list[float]) -> dict[str, int | None]:
    if not values:
        return {"p50": None, "p90": None}
    # "inclusive": p90 stays within what was observed (the default method extrapolated past the maximum)
    p90 = statistics.quantiles(values, n=10, method="inclusive")[-1] if len(values) >= 2 else values[0]
    return {"p50": round(statistics.median(values)), "p90": round(p90)}


def breakdown(timings: list[dict]) -> dict[str, Any]:
    """p50/p90 per stage across many turns."""
    per: dict[str, list[float]] = {}
    for t in timings:
        for k, v in stages(t).items():
            per.setdefault(k, []).append(v)
    return {"turns": len(timings),
            **{k: percentiles(per.get(k, [])) for k in ("first_audio", "end_of_turn", "llm_first_token", "tools",
                                                         "voice")}}
