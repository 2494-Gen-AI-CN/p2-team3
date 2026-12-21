"""Offline tests for the code that decides: masking, policy rules, citation checks, routing.

No test calls Amazon Bedrock. Run with:  python -m pytest -q
"""

import re

import pytest

from src import config, rules
from src import graph as graph_module
from src.graph import INTEGRITY_RE, route_after_review, route_after_triage
from src.ingest import saved_vectors
from src.notes import MAX_PAGE_CHARS, around_highlight, is_on_page, read_page
from src.notes_chunks import SITE_DIR, SITE_URL, load_notes_chunks, pack
from src.path_graph import EDGE_LABELS, path_dot, path_steps, workflow_edges
from src.pii import mask_pii
from src.retrieval import GroundedAnswer, source_url, verify_answer
from src.tools import ToolError, lookup_checkpoint, lookup_learner


# --- R-14 masking ---------------------------------------------------------------------
@pytest.mark.parametrize(
    "text, expected",
    [
        ("mail test.learner@example.com now", "mail [EMAIL] now"),
        ("call 555-234-5678", "call [PHONE]"),
        ("call (555) 234 5678", "call [PHONE]"),
        ("call +1 555.234.5678", "call [PHONE]"),
        ("L-1002 on W10-LAB due 2026-12-18 for 48 hours", "L-1002 on W10-LAB due 2026-12-18 for 48 hours"),
    ],
)
def test_mask_pii(text, expected):
    assert mask_pii(text) == expected


# --- R-08 / R-11 tools ------------------------------------------------------------------
def test_lookup_learner_reads_record():
    row = lookup_learner.invoke({"learner_id": "L-1003"})
    assert row["mentor_review_done"] is False and row["last_failed_qc"] == "QC4"


def test_unknown_learner_raises_readable_error():
    with pytest.raises(ToolError, match="No learner record was found for L-9999"):
        lookup_learner.invoke({"learner_id": "L-9999"})


def test_missing_database_raises_readable_error(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "missing.db")
    with pytest.raises(ToolError, match="unavailable"):
        lookup_checkpoint.invoke({"checkpoint_id": "W10-LAB"})


# --- R-09 policy rules (the reviewer's code checks) ----------------------------------------
def _snap(learner_id, checkpoint_id=None):
    snap = {"learner": lookup_learner.invoke({"learner_id": learner_id})}
    if checkpoint_id:
        snap["checkpoint"] = lookup_checkpoint.invoke({"checkpoint_id": checkpoint_id})
    return snap


@pytest.mark.parametrize(
    "learner, checkpoint, hours, decision, failing",
    [
        ("L-1002", "W10-LAB", 24, "eligible", []),
        ("L-1001", "P2-SHOWCASE", 48, "ineligible", ["POL-EXT §1", "POL-EXT §6"]),
        ("L-1012", "W11-LAB", 48, "ineligible", ["POL-EXT §6"]),
        ("L-1012", "W11-LAB", 24, "eligible", []),
        ("L-1010", "W10-LAB", 24, "ineligible", ["POL-EXT §3"]),  # 79.6% is not 80%
        ("L-1006", "W10-LAB", 24, "ineligible", ["POL-EXT §4"]),
        ("L-1007", "W10-LAB", 24, "ineligible", ["POL-EXT §5"]),
        ("L-1004", "W10-LAB", 72, "ineligible", ["POL-EXT §2"]),
    ],
)
def test_extension_rules(learner, checkpoint, hours, decision, failing):
    clauses = rules.evaluate("extension", _snap(learner, checkpoint), {"requested_hours": hours})
    assert rules.expected_decision(clauses) == decision
    assert [c.clause for c in clauses if not c.passed] == failing


def test_qc_retake_needs_mentor_review():
    clauses = rules.evaluate("qc_retake", _snap("L-1003", "QC4"), {})
    assert [c.clause for c in clauses if not c.passed] == ["POL-QC §2"]
    assert rules.expected_decision(rules.evaluate("qc_retake", _snap("L-1008", "QC4"), {})) == "eligible"


def test_code_review_catches_wrong_decision_and_claims():
    snap = _snap("L-1012", "W11-LAB")
    draft = {"decision": "eligible", "cited_policy_ids": ["POL-EXT"], "response_text": "Your extension has been granted."}
    violations = rules.code_review(draft, "extension", snap, {"requested_hours": 48}, {"POL-EXT"})
    assert any("POL-EXT §6" in v for v in violations)
    assert any("already happened" in v for v in violations)


def test_code_review_flags_unretrieved_citation():
    snap = _snap("L-1001", "P2-SHOWCASE")
    draft = {"decision": "ineligible", "cited_policy_ids": ["POL-EXT", "POL-XYZ"], "response_text": "Not eligible (POL-EXT §1)."}
    violations = rules.code_review(draft, "extension", snap, {"requested_hours": 48}, {"POL-EXT"})
    assert violations == ["Cited policy ids that were never retrieved: POL-XYZ."]


# --- R-03 citation verification -----------------------------------------------------------
DOCS = [{"doc_id": "CUR-W10", "doc_type": "curriculum", "week": "10", "title": "Week 10", "text": "..."}]


def test_unretrieved_citation_is_flagged():
    out = verify_answer(GroundedAnswer(can_answer=True, answer="Week 10.", cited_doc_ids=["CUR-W10", "CUR-W99"]), DOCS)
    assert out["citations"] == ["CUR-W10"] and out["unverified_citations"] == ["CUR-W99"]


def test_answer_without_verified_source_becomes_i_do_not_know():
    out = verify_answer(GroundedAnswer(can_answer=True, answer="A guess.", cited_doc_ids=["CUR-W99"]), DOCS)
    assert out["answer"] == config.I_DO_NOT_KNOW and not out["can_answer"]


def test_cannot_answer_becomes_i_do_not_know():
    out = verify_answer(GroundedAnswer(can_answer=False, answer="", cited_doc_ids=[]), DOCS)
    assert out["answer"] == config.I_DO_NOT_KNOW


# --- R-06 / R-09 routing decided by code ----------------------------------------------------
def test_integrity_guard():
    assert INTEGRITY_RE.search("Write the full Streamlit and LangGraph code for my Project 2 submission.")
    assert not INTEGRITY_RE.search("Can you explain the QC retake policy?")


def test_triage_routes_and_guards():
    assert route_after_triage({"triage": {}, "route": "ops_request"}) == "ops_worker"
    assert route_after_triage({"triage": {"guard": "missing_learner_id"}, "route": "ops_request"}) == "fixed_reply"
    assert route_after_triage({"triage": {}, "route": "out_of_scope"}) == "fixed_reply"
    assert route_after_triage({"triage": {}, "route": "ops_request", "error": "x"}) == "handle_failure"


def test_review_loop_is_capped():
    rejected = {"review_verdict": {"approved": False}, "max_retries": 2}
    assert route_after_review({**rejected, "retry_count": 1}) == "ops_worker"
    assert route_after_review({**rejected, "retry_count": 2}) == "ops_worker"
    assert route_after_review({**rejected, "retry_count": 3}) == "escalate_to_trainer"
    approved = {"review_verdict": {"approved": True}, "retry_count": 0}
    assert route_after_review({**approved, "pending_action": {"x": 1}}) == "human_approval_gate"
    assert route_after_review(approved) == "finalize"


# --- Source links ------------------------------------------------------------------------
def test_only_public_pages_become_links():
    page = "https://2494-gen-ai-cn.github.io/training/index.html"
    assert source_url(page) == page
    assert source_url("Synthetic — written by Team 3 for this project") is None


# --- Notes page --------------------------------------------------------------------------
def test_notes_page_text_is_the_lesson_only():
    title, text = read_page("weeks/week-10/day-5-agentic-ai-and-langgraph-fundamentals.html")
    assert title.startswith("W10·D5") and "conditional" in text
    assert "<" + "script" not in text and "Skip to content" not in text


@pytest.mark.parametrize("page", ["../index.html", "../../README.md", "/etc/passwd", "weeks/nope.html", "assets/js/quiz.js"])
def test_notes_page_name_from_the_browser_is_checked(page):
    with pytest.raises(ValueError):
        read_page(page)


def test_long_page_is_cut_around_the_highlight():
    text = "x " * MAX_PAGE_CHARS + "the needle\n  is here" + " y" * MAX_PAGE_CHARS
    part = around_highlight(text, "the needle is here")
    assert "needle" in part and len(part) <= MAX_PAGE_CHARS
    assert around_highlight("short page", "anything") == "short page"


# --- Course links ------------------------------------------------------------------------
def test_course_links_match_the_notes_site():
    site = (config.ROOT / "notes" / "site" / "index.html").read_text(encoding="utf-8")
    links = (config.DOCS_DIR / "course-links.md").read_text(encoding="utf-8")
    for name in ("repoUrl", "demoRepoUrl", "feedbackFormUrl", "revProUrl", "revOpsUrl"):
        assert re.search(rf'{name}: "([^"]+)"', site).group(1) in links


def test_escaped_url_in_an_answer_is_repaired():
    result = GroundedAnswer(can_answer=True, answer="&quot;https://x.test/?a=1&amp;b=2&quot;", cited_doc_ids=["CUR-LINKS"])
    assert verify_answer(result, [{"doc_id": "CUR-LINKS"}])["answer"] == "https://x.test/?a=1&b=2"


# --- Notes in the search -------------------------------------------------------------------
@pytest.fixture(scope="module")
def notes_chunks():
    return load_notes_chunks()


def test_every_daily_page_is_chunked_with_unique_ids_and_links(notes_chunks):
    pages = {p.relative_to(SITE_DIR).as_posix() for p in SITE_DIR.glob("weeks/*/*.html")}
    assert {c.metadata["source"].removeprefix(SITE_URL) for c in notes_chunks} == pages
    assert len({c.metadata["chunk_id"] for c in notes_chunks}) == len(notes_chunks)
    assert max(len(c.page_content) for c in notes_chunks) < 2 * config.NOTES_CHUNK_SIZE


def test_quiz_and_practice_answers_are_not_searchable(notes_chunks):
    text = "\n".join(c.page_content for c in notes_chunks)
    page = (SITE_DIR / "weeks/week-10/day-5-agentic-ai-and-langgraph-fundamentals.html").read_text(encoding="utf-8")
    quiz = "In a chain and in an agent, who decides the next step, and what does that change"
    assert quiz in page and quiz not in text
    assert "A reducer is the function that joins a node's update" in text


def test_code_stays_with_the_paragraph_before_it():
    lead_in, code = "This loop runs three times:", "```\nfor i in range(3): ...\n```"
    pieces = pack(["x" * 1480, lead_in, code], 1500)
    assert pieces[-1] == f"{lead_in}\n\n{code}"


def test_record_requests_never_search_the_notes(monkeypatch):
    searched = []
    monkeypatch.setattr(graph_module, "retrieve", lambda *a, **k: searched.append("ours") or [])
    monkeypatch.setattr(graph_module, "retrieve_notes", lambda *a, **k: searched.append("notes") or [])
    monkeypatch.setattr(graph_module.roles, "coordinate", lambda *a, **k: 1 / 0)
    graph_module.ops_worker(
        {"request_type": "extension", "triage": {}, "learner_id": "L-1002", "target_checkpoint": "W10-LAB", "masked_message": "x"}
    )
    assert searched == ["ours"]
    monkeypatch.setattr(graph_module, "grounded_answer", lambda *a: 1 / 0)
    monkeypatch.setattr(graph_module, "is_lesson_question", lambda q: False)
    graph_module.curriculum_qa({"masked_message": "x"})
    assert searched == ["ours", "ours"]
    monkeypatch.setattr(graph_module, "is_lesson_question", lambda q: True)
    graph_module.curriculum_qa({"masked_message": "x"})
    assert searched == ["ours", "ours", "ours", "notes"]


def test_saved_vectors_match_the_notes(notes_chunks):
    saved = saved_vectors()
    missing = [c.metadata["chunk_id"] for c in notes_chunks if c.metadata["content_hash"] not in saved]
    assert not missing, "run `python -m src.ingest --save-vectors`"
    assert {len(v) for v in saved.values()} == {1024}


def test_an_answer_must_rest_on_a_sentence_that_is_on_the_page():
    page = "A reducer joins a node's update\n  to the stored value. Nodes return updates."
    assert is_on_page("A reducer joins a node\u2019s update to the stored value.", page)
    assert not is_on_page("Default values are evaluated once, at definition.", page)
    assert not is_on_page("", page) and not is_on_page("a node", page)


# --- The path modal and the README graph ------------------------------------------------
def test_readme_graph_matches_the_code():
    mermaid = (config.ROOT / "README.md").read_text(encoding="utf-8").split("```mermaid")[1].split("```")[0]
    names = {"START": "__start__", "END": "__end__"}
    names |= dict(re.findall(r'\b(N\d+)\["(\w+)', mermaid))
    drawn = re.findall(r"^\s*(\w+)\S*?(?:\[.*?\])? -->(?:\|.*?\|)? (\w+)", mermaid, re.MULTILINE)
    assert sorted((names[a], names[b]) for a, b in drawn) == sorted(workflow_edges())


def test_edge_labels_name_real_edges():
    assert set(EDGE_LABELS) <= set(workflow_edges())


def test_path_highlights_only_the_edges_taken():
    visited = ["mask_and_triage", "ops_worker", "policy_reviewer", "ops_worker", "policy_reviewer", "finalize"]
    lines = path_dot(visited).splitlines()
    bold = {tuple(re.findall(r'"(\w+)"', line)[:2]) for line in lines if "penwidth=3" in line}
    steps = path_steps(visited)
    assert bold == set(zip(steps, steps[1:])) and bold <= set(workflow_edges())
    assert any("(×2)" in line for line in lines if line.startswith('"ops_worker" -> "policy_reviewer"'))


def test_paused_path_ends_at_the_approval_gate():
    steps = path_steps(["mask_and_triage", "ops_worker", "policy_reviewer"], paused=True)
    assert steps[-1] == "human_approval_gate"
