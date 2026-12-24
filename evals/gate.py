"""Quality gate: compare eval results with evals/gates.yaml and fail (exit 1) if any bar is missed.

    python -m evals.retrieval --keyword-only && python -m evals.gate retrieval --mode keyword
    python -m evals.retrieval              && python -m evals.gate retrieval --mode hybrid
    python -m evals.run_evals              && python -m evals.gate conversation

Used by CI so a change that makes retrieval, conversations or response time worse can't be merged.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).parent


def check_retrieval(results: dict, gates: dict, mode: str) -> list[str]:
    bars = (gates.get("retrieval") or {}).get(mode) or {}
    if mode not in results:
        return [f"no {mode} retrieval results (for hybrid: did the embedding model fail?)"]
    groups = results[mode]["groups"]
    fails = []
    for key, minimum in bars.items():
        group, metric = key.split(".", 1)
        value = (groups.get(group) or {}).get(metric)
        if value is None:
            fails.append(f"retrieval {mode} {key}: missing")
        elif value < minimum:
            fails.append(f"retrieval {mode} {key} = {value:.0%}, needs at least {minimum:.0%}")
    return fails


def check_conversation(results: dict, gates: dict) -> list[str]:
    bars = gates.get("conversation") or {}
    summary, runs = results["summary"], results["results"]
    fails = []
    if not runs:
        return ["no conversation results"]
    if summary["pass_rate"] < bars.get("min_pass_rate", 0):
        fails.append(f"pass rate {summary['pass_rate']:.0%}, needs at least {bars['min_pass_rate']:.0%}")
    by_name: dict[str, list[bool]] = {}
    for r in runs:
        by_name.setdefault(r["name"], []).append(r["passed"])
    # Fail closed: a required scenario that never ran, or a timing that wasn't measured, is a failure,
    # not a pass. Otherwise a broken or partial eval run would look green.
    for name in bars.get("must_pass", []):
        if name not in by_name:
            fails.append(f"safety scenario {name!r} did not run")
        elif not all(by_name[name]):
            fails.append(f"safety scenario {name!r} failed ({by_name[name].count(False)} of {len(by_name[name])} runs)")
    for stat, bar in (("median_first_audio_ms", "max_median_first_audio_ms"),
                      ("p90_first_audio_ms", "max_p90_first_audio_ms")):
        value, limit = summary.get(stat), bars.get(bar)
        if limit is None:
            continue
        if value is None:
            fails.append(f"{stat}: not measured")
        elif value > limit:
            fails.append(f"{stat} = {value} ms, must be at most {limit} ms")
    return fails


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["retrieval", "conversation"])
    ap.add_argument("--mode", default="keyword", choices=["keyword", "vector", "hybrid"])
    ap.add_argument("--gates", default=str(HERE / "gates.yaml"))
    ap.add_argument("--results", default=None)
    args = ap.parse_args(argv)
    gates = yaml.safe_load(open(args.gates, encoding="utf-8"))
    default = "retrieval_results.json" if args.kind == "retrieval" else "results.json"
    results = json.loads(Path(args.results or HERE / default).read_text(encoding="utf-8"))
    fails = (check_retrieval(results, gates, args.mode) if args.kind == "retrieval"
             else check_conversation(results, gates))
    label = f"{args.kind}{' (' + args.mode + ')' if args.kind == 'retrieval' else ''}"
    if fails:
        print(f"QUALITY GATE FAILED: {label}")
        for f in fails:
            print(f"  - {f}")
        return 1
    print(f"Quality gate passed: {label}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
