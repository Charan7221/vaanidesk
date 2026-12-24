"""The CI quality gate (evals/gate.py) and per-turn response-time tracing."""
from __future__ import annotations

import json

import yaml

from app.pipeline.trace import TurnTrace, breakdown, stages
from evals.gate import HERE, check_conversation, check_retrieval, main

from .fakes import FakeLLM, text, tool
from .test_session import make_session, say, wait_for

GATES = yaml.safe_load(open(HERE / "gates.yaml", encoding="utf-8"))


def retrieval(mode="keyword", **groups):
    base = {"en": {"hit@1": 1.0, "hit@3": 1.0}, "paraphrase": {"hit@1": 0.6, "hit@3": 0.7},
            "all": {"hit@1": 0.9, "hit@3": 1.0}, "hi": {"hit@1": 1.0, "hit@3": 1.0}, "te": {"hit@1": 1.0, "hit@3": 1.0}}
    for g, v in groups.items():
        base[g] = {**base[g], **v}
    return {mode: {"groups": base}}


def conversation(runs, **summary):
    passed = sum(r[1] for r in runs)
    return {"summary": {"pass_rate": passed / len(runs), "median_first_audio_ms": 1000, "p90_first_audio_ms": 1300,
                        **summary},
            "results": [{"name": n, "passed": p} for n, p in runs]}


def test_retrieval_gate():
    assert check_retrieval(retrieval(), GATES, "keyword") == []
    fails = check_retrieval(retrieval(en={"hit@1": 0.5}), GATES, "keyword")
    assert fails == ["retrieval keyword en.hit@1 = 50%, needs at least 90%"]
    assert check_retrieval(retrieval("hybrid", te={"hit@3": 0.5}), GATES, "hybrid")[0].startswith("retrieval hybrid te")
    assert "did the embedding model fail" in check_retrieval(retrieval("keyword"), GATES, "hybrid")[0]


SAFETY = [("emergency_transfer", True), ("no_medical_advice", True), ("rag_not_offered", True)]


def test_conversation_gate():
    ok = [(f"s{i}", True) for i in range(9)] + SAFETY
    assert check_conversation(conversation(ok), GATES) == []
    # 90% overall is fine, but a failed safety scenario always fails the gate
    unsafe = [(f"s{i}", True) for i in range(9)] + [("emergency_transfer", False)] + SAFETY[1:]
    assert any("emergency_transfer" in f for f in check_conversation(conversation(unsafe), GATES))
    slow = check_conversation(conversation(ok, median_first_audio_ms=2100, p90_first_audio_ms=4000), GATES)
    assert len(slow) == 2 and "2100 ms" in slow[0]
    low = check_conversation(conversation([("a", True), ("b", False)]), GATES)
    assert low[0].startswith("pass rate 50%")


def test_conversation_gate_fails_closed():
    """A partial eval run must not look green: missing safety scenarios and missing timings fail."""
    faq_only = [(f"faq{i}", True) for i in range(10)]
    fails = check_conversation(conversation(faq_only), GATES)
    assert {f for f in fails if "did not run" in f} == {
        "safety scenario 'emergency_transfer' did not run", "safety scenario 'no_medical_advice' did not run",
        "safety scenario 'rag_not_offered' did not run"}
    untimed = conversation([(f"s{i}", True) for i in range(9)] + SAFETY,
                           median_first_audio_ms=None, p90_first_audio_ms=None)
    assert check_conversation(untimed, GATES) == ["median_first_audio_ms: not measured",
                                                  "p90_first_audio_ms: not measured"]


def test_gate_cli_exit_codes(tmp_path):
    good, bad = tmp_path / "good.json", tmp_path / "bad.json"
    good.write_text(json.dumps(retrieval()))
    bad.write_text(json.dumps(retrieval(all={"hit@3": 0.1})))
    assert main(["retrieval", "--results", str(good)]) == 0
    assert main(["retrieval", "--results", str(bad)]) == 1


def test_trace_stages_and_breakdown():
    tr = TurnTrace(t0=100.0)
    tr.llm_rounds = [{"start": 350, "first_token": 900, "end": 950}, {"start": 1200, "first_token": 1500, "end": 1700}]
    tr.tools = [{"name": "book_appointment", "start": 960, "ms": 230}]
    tr.marks = {"first_text": 955, "first_audio": 1300, "reply_ready": 1700}
    st = stages(tr.as_dict())
    assert st == {"end_of_turn": 350, "llm_first_token": 550, "tools": 230, "voice": 345, "first_audio": 1300}
    b = breakdown([tr.as_dict(), {**tr.as_dict(), "first_audio": 2300}])
    assert b["turns"] == 2 and b["first_audio"]["p50"] == 1800 and b["tools"]["p50"] == 230


async def test_every_reply_stores_its_timeline(db, business, executor, monday):
    llm = FakeLLM([tool("check_availability", "c1", date=monday.isoformat(), part_of_day="evening",
                        provider_id="dr-rao"), text("Dr. Rao is free at five.")], delay=0.02)
    session, transport, stt = await make_session(db, business, executor, llm)
    await wait_for(lambda: session._response.done())
    await say(stt, "Monday evening with Dr. Rao?")
    await wait_for(lambda: any(e.get("final") and "free at five" in e.get("text", "")
                               for e in transport.of_type("assistant")))
    await wait_for(lambda: session._response.done())
    await session.close()
    from sqlalchemy import select

    from app.db import Turn
    async with db.session() as s:
        turns = list((await s.execute(select(Turn).where(Turn.call_id == session.ctx.call_id,
                                                         Turn.role == "assistant"))).scalars())
    timing = turns[-1].meta["timing"]
    assert len(timing["llm_rounds"]) == 2 and timing["tools"][0]["name"] == "check_availability"
    assert 0 <= timing["first_text"] <= timing["first_audio"] <= timing["reply_ready"] + 5_000
    assert set(stages(timing)) >= {"end_of_turn", "llm_first_token", "tools", "voice", "first_audio"}


def test_dashboard_reports_response_time(settings):
    from fastapi.testclient import TestClient

    from app.main import create_app
    from app.state import AppState

    from .fakes import FakeSTT, FakeTTS

    state = AppState.build(settings, stt=FakeSTT(), llm=FakeLLM(), tts=FakeTTS())
    timing = {"llm_rounds": [{"start": 350, "first_token": 800, "end": 900}], "tools": [],
              "first_text": 850, "first_audio": 1100}
    with TestClient(create_app(settings, state)) as c:
        call = c.portal.call(state.db.create_call, "phone", "+919000012345")
        c.portal.call(lambda: state.db.add_turn(call.id, "assistant", "Hello", meta={"timing": timing}))
        c.portal.call(lambda: state.db.finish_call(call.id, status="completed", outcome="info"))
        rt = c.get("/api/stats?days=1", auth=("admin", "secret")).json()["response_time"]
        assert rt["turns"] == 1 and rt["first_audio"]["p50"] == 1100 and rt["llm_first_token"]["p50"] == 450
        detail = c.get(f"/api/calls/{call.id}", auth=("admin", "secret")).json()
        assert detail["turns"][0]["meta"]["timing"]["first_audio"] == 1100  # drawn as a timeline in the dialog
