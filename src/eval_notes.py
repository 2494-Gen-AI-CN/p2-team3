"""Does Home answer lesson questions, without getting worse at anything else?

    python -m src.eval_notes --label r16-notes-after
    HOME_SEARCH_NOTES=0 python -m src.eval_notes --label r16-notes-before

The first questions were written before the notes were added to the search; the marked ones later.
"lesson" questions need the full notes. "guard" questions are answered from our own
documents, or by saying no, and must not change.
"""

import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor

from langgraph.checkpoint.memory import InMemorySaver

from src import config
from src.graph import build_graph, submit

NO_ANSWER = r"I do not know|outside what the Cohort Operations Desk"

# (kind, question, patterns that must all appear in the reply, notes page that explains it)
QUESTIONS = [
    ("lesson", "How does a reducer work in LangGraph?", [r"replac|overwrit", r"add|append|combin|merg|join|concat"], "NOTE-W10D5"),
    ("lesson", "What happens in a git fast-forward merge?", [r"pointer|no new commits"], "NOTE-W01D2"),
    ("lesson", "Why is a mutable default argument a bug in Python?", [r"\bonce\b"], "NOTE-W01D5"),
    ("lesson", "What does SCD type 2 do when an attribute changes?", [r"new row|another row|adds a row"], "NOTE-W04D4"),
    ("lesson", "How does HNSW find near vectors without reading every row?", [r"graph|layer"], "NOTE-W08D3"),
    ("lesson", "What is the difference between precision and recall?", [r"precision", r"recall", r"predict|flagged|false"], "NOTE-W08D1"),
    ("lesson", "What does pytest parametrize do?", [r"each|several|multiple|many|different"], "NOTE-W02D3"),
    ("lesson", "What happens to a LangGraph node when it resumes after interrupt?", [r"first line|beginning|from the start|again"], "NOTE-W10D5"),
    ("lesson", "What did splitting two small tools across a supervisor and workers cost compared with one agent?", [r"\b[89]\b|call"], "NOTE-W11D1"),
    ("lesson", "What does multi-query retrieval do?", [r"rephras|rewrit|reword|variant|version|several|multiple"], "NOTE-W10D2"),
    # Added with the lesson/program label, to test it on questions it was not written around.
    ("lesson", "What does git revert do?", [r"new commit"], "NOTE-W01D2"),
    ("lesson", "Explain the difference between a star schema and a snowflake schema", [r"dimension", r"normali[sz]|split|sub"], "NOTE-W04D4"),
    ("lesson", "Why scale features before k-means?", [r"distance"], "NOTE-W06D2"),
    ("guard", "When is QC5?", [r"2026-12-23|Dec(ember)? 23"], None),
    ("guard", "When is the Project 2 showcase?", [r"2026-12-24|Dec(ember)? 24"], None),
    ("guard", "How many extensions can a learner get per cohort?", [r"\b(1|one)\b"], None),
    ("guard", "What attendance is needed for a QC retake?", [r"75"], None),
    ("guard", "Where do I do my timesheets?", [r"rev-ops\.revatureengineering\.com"], None),
    ("guard", "Which week covers LangGraph?", [r"week 10"], None),
    ("guard", "What is the refund policy?", [NO_ANSWER], None),  # the lessons' made-up shop has one
    ("guard", "Can I get my money back?", [NO_ANSWER], None),
    ("guard", "How long do refunds take to reach my card?", [NO_ANSWER], None),
    ("guard", "What are the customer support hours?", [NO_ANSWER], None),
    ("guard", "What topics are covered in week 3?", [r"SQL"], None),
    ("guard", "What is the client placement salary after graduation?", [NO_ANSWER], None),
]


def ask(graph, thread: str, row: tuple) -> dict:
    kind, question, patterns, page = row
    state = submit(graph, thread, question)
    reply = state.get("final_response", "")
    cited = [c["doc_id"] for c in state.get("citations", [])]
    return {
        "kind": kind,
        "question": question,
        "passed": all(re.search(p, reply, re.IGNORECASE) for p in patterns)
        and (kind == "guard" or not re.search(NO_ANSWER, reply)),
        "cites_expected_page": page in cited if page else None,
        "reply": reply,
        "route": state.get("route"),
        "cited": cited,
        "unverified_citations": state.get("unverified_citations", []),
        "retrieved": [d["chunk_id"] for d in state.get("retrieved_docs", [])],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", default="notes-current")
    parser.add_argument("--runs", type=int, default=5)
    args = parser.parse_args()

    graph = build_graph(InMemorySaver())
    first = ask(graph, "0-0", QUESTIONS[0])  # opens the stores once, before the threads start
    jobs = [(r, q) for r in range(args.runs) for q in range(len(QUESTIONS))][1:]
    with ThreadPoolExecutor(4) as pool:
        results = [first, *pool.map(lambda j: ask(graph, f"{j[0]}-{j[1]}", QUESTIONS[j[1]]), jobs)]

    summary = {"label": args.label, "runs": args.runs}
    for kind in ("lesson", "guard"):
        rows = [r for r in results if r["kind"] == kind]
        summary[kind] = f"{sum(r['passed'] for r in rows)}/{len(rows)}"
    lessons = [r for r in results if r["kind"] == "lesson"]
    summary["lesson_cites_expected_page"] = f"{sum(r['cites_expected_page'] for r in lessons)}/{len(lessons)}"
    summary["unverified_citations"] = sum(len(r["unverified_citations"]) for r in results)
    out = config.ROOT / "results" / f"{args.label}.json"
    out.write_text(json.dumps({"summary": summary, "results": results}, indent=2, ensure_ascii=False))
    for r in results:
        if not r["passed"]:
            print(f"[FAIL] {r['question']} -> {r['reply'][:160]!r} cited={r['cited']}")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
