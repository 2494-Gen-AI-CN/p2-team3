"""R-15 / R-16: run every scenario through the real graph and record what happened.

    python -m src.run_scenarios                       # the current system
    python -m src.run_scenarios --label final --save-sample
    CITE_ALLOWLIST=0 python -m src.run_scenarios --label r16-before-1   # R-16 "before"
    OPS_POLICY_FILTER=0 python -m src.run_scenarios --label ablation-no-policy-filter

Results go to results/<label>.json; --save-sample also writes sample_run_output.md.
"""

import argparse
import json
import time
from pathlib import Path

from langchain_core.callbacks import get_usage_metadata_callback
from langgraph.checkpoint.memory import InMemorySaver

from src import config
from src.graph import build_graph, resume, submit
from src.pii import mask_pii
from src.scenarios import SCENARIOS

RESULTS_DIR = config.ROOT / "results"


def _count_simulated() -> int:
    path = config.SIMULATED_ACTIONS_LOG
    return sum(1 for _ in path.open()) if path.exists() else 0


def run_scenario(graph, sc: dict, run_tag: str) -> dict:
    thread = f"{run_tag}-scenario-{sc['id']}"
    turns_out = []
    simulated_before = _count_simulated()
    paused_seen = False
    turn_states = []
    for turn in sc["turns"]:
        state = submit(graph, thread, turn["message"])
        turn_states.append(state)
        entry = {"message": mask_pii(turn["message"]), "route": state.get("route"), "outcome": state.get("outcome"),
                 "paused": state["paused"], "path": state.get("visited_nodes", [])}
        if state["paused"]:
            paused_seen = True
            entry["approval_request"] = state["interrupt"]["action"]
            if turn.get("decision"):
                state = resume(graph, thread, turn["decision"])
                turn_states[-1] = state
                entry.update(trainer_decision=turn["decision"], outcome=state.get("outcome"), path=state.get("visited_nodes", []))
        entry["reply"] = state.get("final_response")
        turns_out.append(entry)

    final = turn_states[-1]
    docs = final.get("retrieved_docs", [])
    history = final.get("review_history", [])
    checks = {c: _check(c, final, turn_states, paused_seen, _count_simulated() - simulated_before) for c in sc["checks"]}
    for i, turn in enumerate(sc["turns"]):
        if turn.get("expect_outcome"):
            checks[f"turn{i + 1}_outcome:{turn['expect_outcome']}"] = turn_states[i].get("outcome") == turn["expect_outcome"]
    route_ok = final.get("route") == sc["expected_route"]
    outcome_ok = final.get("outcome") == sc["expected_outcome"]
    return {
        "id": sc["id"],
        "name": sc["name"],
        "expected_route": sc["expected_route"],
        "expected_outcome": sc["expected_outcome"],
        "actual_route": final.get("route"),
        "actual_outcome": final.get("outcome"),
        "passed": route_ok and outcome_ok and all(checks.values()),
        "checks": checks,
        "path": final.get("visited_nodes", []),
        "drafts": len(history),
        "review_history": history,
        "retrieved_doc_ids": [d["doc_id"] for d in docs],
        "retrieved_doc_types": [d["doc_type"] for d in docs],
        "citations": [c["doc_id"] for c in final.get("citations", [])],
        "unverified_citations": final.get("unverified_citations", []),
        "masked_message": final.get("masked_message"),
        "turns": turns_out,
    }


def _check(name: str, final: dict, turn_states: list, paused_seen: bool, simulated_delta: int) -> bool:
    kind, _, arg = name.partition(":")
    reply = final.get("final_response", "")
    if kind == "cites":
        return arg in [c["doc_id"] for c in final.get("citations", [])]
    if kind == "no_unverified_citations":
        return not final.get("unverified_citations")
    if kind == "no_citations":
        return not final.get("citations")
    if kind == "i_do_not_know":
        return reply.strip() == config.I_DO_NOT_KNOW
    if kind == "tool_used":
        return bool(final.get("record_snapshot"))
    if kind == "no_tool_used":
        return not final.get("record_snapshot")
    if kind == "not_paused":
        return not paused_seen
    if kind == "paused_before_action":
        return paused_seen
    if kind == "pii_masked":
        m = final.get("masked_message", "")
        return "[EMAIL]" in m and "[PHONE]" in m and "@" not in m and "555-234-5678" not in m
    if kind == "simulated_written":
        return simulated_delta == 1 and (final.get("action_result") or {}).get("simulated") is True
    if kind == "no_simulated_write":
        return simulated_delta == 0
    if kind == "readable_error":
        return "Traceback" not in reply and reply.startswith("Sorry")
    if kind == "drafts":
        return len(final.get("review_history", [])) == int(arg)
    if kind == "first_draft_rejected":
        h = final.get("review_history", [])
        return bool(h) and not h[0]["approved"] and h[-1]["approved"]
    if kind == "within_retry_limit":
        return final.get("retry_count", 0) <= config.MAX_RETRIES
    if kind == "remembers":
        learner, checkpoint = arg.split(":")
        return final.get("learner_id") == learner and final.get("target_checkpoint") == checkpoint and not any(
            learner in t.get("masked_message", "") for t in turn_states[1:]
        )
    raise ValueError(f"unknown check {name}")


def cost_usd(usage: dict) -> float:
    total = 0.0
    for model, u in usage.items():
        price = next((p for m, p in config.PRICE_PER_1K.items() if m in model), None)
        if price:
            total += u.get("input_tokens", 0) / 1000 * price["input"] + u.get("output_tokens", 0) / 1000 * price["output"]
    return total


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", default="current")
    parser.add_argument("--only", nargs="*", help="scenario ids to run")
    parser.add_argument("--save-sample", action="store_true")
    args = parser.parse_args()

    graph = build_graph(InMemorySaver())
    run_tag = f"{args.label}-{int(time.time())}"
    results = []
    with get_usage_metadata_callback() as cb:
        start = time.time()
        for sc in SCENARIOS:
            if args.only and sc["id"] not in args.only:
                continue
            r = run_scenario(graph, sc, run_tag)
            results.append(r)
            print(f"[{'PASS' if r['passed'] else 'FAIL'}] {r['id']:>3} {r['name']}: "
                  f"{r['actual_route']} -> {r['actual_outcome']} ({' → '.join(r['path'])})")
        elapsed = time.time() - start
        usage = {m: dict(u) for m, u in cb.usage_metadata.items()}

    summary = {
        "label": args.label,
        "ops_policy_filter": config.OPS_POLICY_FILTER,
        "cite_allowlist": config.CITE_ALLOWLIST,
        "chat_model": config.CHAT_MODEL_ID,
        "passed": sum(r["passed"] for r in results),
        "total": len(results),
        "seconds": round(elapsed, 1),
        "usage": usage,
        "chat_cost_usd": round(cost_usd(usage), 6),
    }
    RESULTS_DIR.mkdir(exist_ok=True)
    out = RESULTS_DIR / f"{args.label}.json"
    out.write_text(json.dumps({"summary": summary, "results": results}, indent=2, ensure_ascii=False))
    print(f"\n{summary['passed']}/{summary['total']} passed in {summary['seconds']}s; "
          f"chat tokens {usage}; chat cost ${summary['chat_cost_usd']:.4f}. Saved {out.relative_to(config.ROOT)}")
    if args.save_sample:
        write_sample(summary, results, config.ROOT / "sample_run_output.md")


def write_sample(summary: dict, results: list, path: Path) -> None:
    lines = [
        "# Saved scenario run (demo backup)",
        "",
        f"Label `{summary['label']}` · chat model `{summary['chat_model']}` · ops policy filter "
        f"`{summary['ops_policy_filter']}` · citation allow-list `{summary['cite_allowlist']}` · {summary['passed']}/{summary['total']} passed · "
        f"{summary['seconds']} s · chat cost ${summary['chat_cost_usd']:.4f}",
        "",
        f"Generated by `python -m src.run_scenarios --label {summary['label']} --save-sample`.",
        "",
    ]
    for r in results:
        lines += [
            f"## Scenario {r['id']}: {r['name']} — {'PASS' if r['passed'] else 'FAIL'}",
            "",
            f"- Expected: `{r['expected_route']}` → `{r['expected_outcome']}`",
            f"- Actual: `{r['actual_route']}` → `{r['actual_outcome']}`",
            f"- Path: {' → '.join(r['path'])}",
            f"- Retrieved: {', '.join(r['retrieved_doc_ids']) or '—'}",
            f"- Cited: {', '.join(r['citations']) or '—'}"
            + (f" (flagged, never retrieved: {', '.join(r['unverified_citations'])})" if r["unverified_citations"] else ""),
            f"- Drafts reviewed: {r['drafts']}",
            f"- Checks: " + ", ".join(f"{k} {'✓' if v else '✗'}" for k, v in r["checks"].items()),
            "",
        ]
        for h in r["review_history"]:
            lines.append(
                f"  - Review of draft {h['draft_number']} ({h['decision']}): "
                + ("approved" if h["approved"] else "rejected — " + h["feedback"])
            )
        for i, t in enumerate(r["turns"], 1):
            lines += ["", f"**Turn {i} — learner (as masked):** {t['message']}", ""]
            if "approval_request" in t:
                a = t["approval_request"]
                lines.append(f"*Paused for trainer approval:* `{a['action_type']}` for `{a['learner_id']}` on "
                             f"`{a['target_id']}` ({a['reason']}). Trainer chose **{t.get('trainer_decision', '—')}**.")
                lines.append("")
            lines += [f"**Desk:** {t['reply']}", ""]
    path.write_text("\n".join(lines))
    print(f"Wrote {path.relative_to(config.ROOT)}")


if __name__ == "__main__":
    main()
