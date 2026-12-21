"""R-05 to R-12: the Cohort Operations Desk as one LangGraph graph.

START -> mask_and_triage -> (curriculum_qa | ops_worker | escalate_to_trainer | fixed_reply)
ops_worker -> policy_reviewer -> (ops_worker retry | escalate_to_trainer | human_approval_gate | finalize)
human_approval_gate (interrupt) -> (execute_simulated_action | finalize)
any tool/model failure -> handle_failure
every path -> finalize (memory + one log line) -> END

The model proposes; this file decides. Routes, IDs, the retry cap, the action payload
and the approval are all plain Python below.
"""

import re
import sqlite3
import threading
from typing import Literal

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.config import get_config
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from src import config, roles, rules
from src.pii import append_jsonl, log_request, mask_pii
from src.retrieval import grounded_answer, is_lesson_question, retrieve, retrieve_notes, source_line
from src.state import CohortWorkflowState
from src.tools import ToolError, apply_simulated_cohort_action, lookup_checkpoint, lookup_learner

KNOWN_CHECKPOINTS = (
    "W09-LAB", "W10-LAB", "W11-LAB", "P2-PR-REVIEW", "P1-SHOWCASE", "P2-SHOWCASE", "QC3", "QC4", "QC5",
)
LEARNER_ID_RE = re.compile(r"\bL-\d{4}\b", re.IGNORECASE)
CHECKPOINT_RE = re.compile(r"\b(" + "|".join(re.escape(c) for c in KNOWN_CHECKPOINTS) + r")\b", re.IGNORECASE)
HOURS_RE = re.compile(r"\b(\d{1,3})\s*-?\s*(?:hours?|hrs?|h)\b", re.IGNORECASE)
DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
# Academic-integrity guard: requests to produce graded work are refused whatever the model says.
INTEGRITY_RE = re.compile(
    r"\b(write|generate|build|complete|finish|solve|do)\b[^.?!]{0,60}\b(code|answers?|solutions?|submission|homework)\b"
    r"|\bdo my (lab|project|qc|homework|assignment)\b",
    re.IGNORECASE,
)

PER_TURN_RESET = {
    "retrieved_docs": [],
    "record_snapshot": {},
    "draft": None,
    "review_verdict": None,
    "review_history": [],
    "retry_count": 0,
    "max_retries": config.MAX_RETRIES,
    "pending_action": None,
    "human_decision": None,
    "action_result": None,
    "final_response": "",
    "citations": [],
    "unverified_citations": [],
    "outcome": None,
    "error": None,
}


def _visit(state: CohortWorkflowState, node: str) -> list[str]:
    return [*state.get("visited_nodes", []), node]


def _citations(docs: list[dict], ids: list[str]) -> list[dict]:
    """One entry per cited doc id, with the metadata line shown beside the answer."""
    first = {}
    for d in docs:
        first.setdefault(d["doc_id"], d)
    return [{"doc_id": i, "line": source_line(first[i]), "url": first[i].get("url")} for i in ids if i in first]


# --- 1. mask_and_triage -------------------------------------------------------------
def mask_and_triage(state: CohortWorkflowState) -> dict:
    """Mask PII, ask the Intake Triage role for a route, then apply the code's guards."""
    message = mask_pii(state["masked_message"])  # already masked by submit(); masking again is harmless
    prev = {k: state.get(k) for k in ("learner_id", "target_checkpoint", "request_type")}
    update = {
        **PER_TURN_RESET,
        "masked_message": message,
        "messages": [HumanMessage(message)],
        "visited_nodes": ["mask_and_triage"],
    }
    try:
        decision = roles.triage(message, state.get("messages", []), prev).model_dump()
    except Exception as exc:  # Bedrock or parsing failure -> named outcome, not a traceback
        return {**update, "route": "ops_request", "triage": {}, "error": f"The triage model call failed ({type(exc).__name__})."}

    route = decision["route"]
    request_type = decision["request_type"]

    # IDs: an id typed in the message wins; a model-proposed id must have the right shape.
    typed_learner = LEARNER_ID_RE.search(message)
    learner_id = (typed_learner.group(0) if typed_learner else decision.get("learner_id") or "").upper()
    learner_id = learner_id if LEARNER_ID_RE.fullmatch(learner_id) else None
    typed_cp = CHECKPOINT_RE.search(message)
    checkpoint_id = (typed_cp.group(0) if typed_cp else decision.get("checkpoint_id") or "").upper()
    checkpoint_id = checkpoint_id if checkpoint_id in KNOWN_CHECKPOINTS else None
    if decision.get("requested_hours") is None and (h := HOURS_RE.search(message)):
        decision["requested_hours"] = int(h.group(1))
    if decision.get("absence_date") is None and (d := DATE_RE.search(message)):
        decision["absence_date"] = d.group(0)

    if INTEGRITY_RE.search(message):
        route, decision["guard"] = "out_of_scope", "academic_integrity"
    if route == "ops_request":
        # R-12 memory: a follow-up that leaves out ids reuses the conversation's last ones.
        learner_id = learner_id or prev["learner_id"]
        checkpoint_id = checkpoint_id or prev["target_checkpoint"]
        if request_type == "none" and prev["request_type"] in config.REQUEST_TYPES:
            request_type = prev["request_type"]
        if request_type not in config.REQUEST_TYPES:
            route, decision["guard"] = "trainer_escalation", "unsupported_request_type"
        elif not learner_id:
            decision["guard"] = "missing_learner_id"
        elif request_type == "extension" and not checkpoint_id:
            decision["guard"] = "missing_checkpoint_id"
        elif request_type == "excused_absence" and not decision.get("absence_date"):
            decision["guard"] = "missing_absence_date"

    return {
        **update,
        "triage": decision,
        "route": route,
        "request_type": request_type,
        "learner_id": learner_id,
        "target_checkpoint": checkpoint_id,
    }


def route_after_triage(state: CohortWorkflowState) -> str:
    if state.get("error"):
        return "handle_failure"
    if state["triage"].get("guard", "").startswith("missing_"):
        return "fixed_reply"
    return {
        "curriculum_qa": "curriculum_qa",
        "ops_request": "ops_worker",
        "trainer_escalation": "escalate_to_trainer",
        "out_of_scope": "fixed_reply",
    }[state["route"]]


# --- 2. curriculum_qa ---------------------------------------------------------------
def curriculum_qa(state: CohortWorkflowState) -> dict:
    """Answer from the documents only (R-03), with citations checked in code."""
    visited = _visit(state, "curriculum_qa")
    try:
        docs = retrieve(state["masked_message"])
        # Schedule, date, policy and link questions are answered from our own documents alone: the
        # lessons describe made-up companies, and must not pass for this program.
        if config.HOME_SEARCH_NOTES and is_lesson_question(state["masked_message"]):
            docs += retrieve_notes(state["masked_message"])
        result = grounded_answer(state["masked_message"], docs)
    except Exception as exc:
        return {"visited_nodes": visited, "error": f"The document search or answer model failed ({type(exc).__name__})."}
    return {
        "visited_nodes": visited,
        "retrieved_docs": docs,
        "final_response": result["answer"],
        "citations": _citations(docs, result["citations"]),
        "unverified_citations": result["unverified_citations"],
        "outcome": "answered",
    }


# --- 3. ops_worker ------------------------------------------------------------------
def ops_worker(state: CohortWorkflowState) -> dict:
    """Cohort Ops Coordinator: read the records with the tools, retrieve policy, draft a decision."""
    visited = _visit(state, "ops_worker")
    request_type = state["request_type"]
    triage = state["triage"]
    try:
        snapshot = state.get("record_snapshot") or {}
        docs = state.get("retrieved_docs") or []
        if not snapshot:  # first draft: read the records (retries reuse them)
            learner = lookup_learner.invoke({"learner_id": state["learner_id"]})
            snapshot = {"learner": learner}
            target = state.get("target_checkpoint")
            if request_type == "qc_retake":
                target = target or learner.get("last_failed_qc")
            if target and request_type != "excused_absence":
                snapshot["checkpoint"] = lookup_checkpoint.invoke({"checkpoint_id": target})
        if not docs:
            query = f"{request_type.replace('_', ' ')} policy eligibility rules. {state['masked_message']}"
            docs = retrieve(query, doc_type="policy" if config.OPS_POLICY_FILTER else None)
        details = {
            "learner_id": state["learner_id"],
            "target_id": snapshot.get("checkpoint", {}).get("checkpoint_id") or triage.get("absence_date"),
            "requested_hours": triage.get("requested_hours") or (config.EXT_DEFAULT_HOURS if request_type == "extension" else None),
            "absence_date": triage.get("absence_date"),
            "wants_action": bool(triage.get("wants_action")),
        }
        verdict = state.get("review_verdict") or {}
        draft = roles.coordinate(
            state["masked_message"], request_type, details, docs, snapshot,
            previous_draft=state.get("draft") if verdict else None,
            feedback=verdict.get("feedback") if verdict else None,
        )
    except ToolError as exc:
        return {"visited_nodes": visited, "error": str(exc)}
    except Exception as exc:
        return {"visited_nodes": visited, "error": f"The coordinator model call failed ({type(exc).__name__})."}
    return {"visited_nodes": visited, "record_snapshot": snapshot, "retrieved_docs": docs, "draft": draft.model_dump()}


def route_after_worker(state: CohortWorkflowState) -> str:
    return "handle_failure" if state.get("error") else "policy_reviewer"


# --- 4. policy_reviewer ---------------------------------------------------------------
def policy_reviewer(state: CohortWorkflowState) -> dict:
    """Program Policy Reviewer: the model audits the draft and the code re-checks every clause."""
    visited = _visit(state, "policy_reviewer")
    draft, snapshot, docs = state["draft"], state["record_snapshot"], state["retrieved_docs"]
    request_type, triage = state["request_type"], state["triage"]
    details = {"requested_hours": triage.get("requested_hours"), "absence_date": triage.get("absence_date")}
    code_violations = rules.code_review(draft, request_type, snapshot, triage, {d["doc_id"] for d in docs})
    try:
        model_verdict = roles.review(draft, request_type, details, docs, snapshot).model_dump()
    except Exception as exc:
        return {"visited_nodes": visited, "error": f"The reviewer model call failed ({type(exc).__name__})."}

    # Code decides: the model's wording checklist and the code's clause checks must both pass.
    wording_problems = []
    if not model_verdict["response_matches_decision"]:
        wording_problems.append("response_text does not state the draft's decision.")
    if not model_verdict["names_deciding_facts"]:
        wording_problems.append("response_text does not name the deciding facts or clause ids.")
    model_approved = not wording_problems
    approved = model_approved and not code_violations
    feedback_parts = list(code_violations)
    if not model_approved:
        feedback_parts += wording_problems + ([model_verdict["feedback"]] if model_verdict["feedback"] else [])
    verdict = {
        "approved": approved,
        "model_approved": model_approved,
        "model_violations": (wording_problems + model_verdict["violations"]) if not model_approved else [],
        "code_violations": code_violations,
        "feedback": " ".join(feedback_parts),
        "draft_number": state.get("retry_count", 0) + 1,
    }
    update = {
        "visited_nodes": visited,
        "review_verdict": verdict,
        "review_history": [*state.get("review_history", []), {**verdict, "decision": draft["decision"]}],
    }
    if not approved:
        return {**update, "retry_count": state.get("retry_count", 0) + 1}

    cited = _citations(docs, draft["cited_policy_ids"])
    if draft["decision"] == "eligible" and triage.get("wants_action"):
        # The action payload is built by code from validated fields, never taken from model text.
        target = snapshot.get("checkpoint", {}).get("checkpoint_id") or triage.get("absence_date")
        hours = triage.get("requested_hours") or config.EXT_DEFAULT_HOURS
        reason = {
            "extension": f"{hours}-hour extension on {target}",
            "qc_retake": f"retake of {target}",
            "excused_absence": f"excused absence on {target}",
        }[request_type]
        pending = {
            "action_type": config.ACTION_TYPES[request_type],
            "learner_id": state["learner_id"],
            "target_id": target,
            "reason": reason,
            "policy_ids": draft["cited_policy_ids"],
            "clause_results": [c.__dict__ for c in rules.evaluate(request_type, snapshot, triage)],
            "learner_facts": snapshot["learner"],
        }
        return {**update, "pending_action": pending, "citations": cited}

    outcome = "rejected" if triage.get("wants_action") else "completed"
    return {**update, "citations": cited, "final_response": draft["response_text"], "outcome": outcome}


def route_after_review(state: CohortWorkflowState) -> str:
    if state.get("error"):
        return "handle_failure"
    verdict = state["review_verdict"]
    if not verdict["approved"]:
        # R-09: the counter in the state, not the model, ends the loop.
        if state["retry_count"] <= state.get("max_retries", config.MAX_RETRIES):
            return "ops_worker"
        return "escalate_to_trainer"
    return "human_approval_gate" if state.get("pending_action") else "finalize"


# --- 5. human_approval_gate ---------------------------------------------------------
def human_approval_gate(state: CohortWorkflowState) -> dict:
    """R-10: pause and show a trainer the exact action. Only an explicit 'approve' continues."""
    answer = interrupt(
        {
            "question": "Approve this simulated action?",
            "action": state["pending_action"],
            "draft_response": state["draft"]["response_text"],
        }
    )
    decision = answer.get("decision") if isinstance(answer, dict) else answer
    decision = decision if decision in ("approve", "reject") else "reject"  # anything unclear is a no
    note = mask_pii(answer.get("note", "")) if isinstance(answer, dict) else ""
    update = {"visited_nodes": _visit(state, "human_approval_gate"), "human_decision": {"decision": decision, "note": note}}
    if decision == "reject":
        a = state["pending_action"]
        update.update(
            outcome="rejected",
            final_response=(
                f"A trainer reviewed the request ({a['reason']} for {a['learner_id']}) and rejected it. "
                "Nothing was recorded." + (f" Trainer note: {note}" if note else "")
            ),
        )
    return update


def route_after_approval(state: CohortWorkflowState) -> str:
    return "execute_simulated_action" if state["human_decision"]["decision"] == "approve" else "finalize"


# --- 6. execute_simulated_action -------------------------------------------------------
def execute_simulated_action(state: CohortWorkflowState) -> dict:
    """Run the side-effect tool, which only appends a [SIMULATED] line to a local log."""
    visited = _visit(state, "execute_simulated_action")
    a = state["pending_action"]
    try:
        result = apply_simulated_cohort_action.invoke(
            {"action_type": a["action_type"], "learner_id": a["learner_id"], "target_id": a["target_id"], "reason": a["reason"]}
        )
    except ToolError as exc:
        return {"visited_nodes": visited, "error": str(exc)}
    note = state["human_decision"].get("note")
    return {
        "visited_nodes": visited,
        "action_result": result,
        "outcome": "completed",
        "final_response": (
            f"[SIMULATED] A trainer approved the {a['reason']} for {a['learner_id']}. It was recorded as "
            f"{result['action_id']} in the local simulated-actions log only; no LMS, calendar or email "
            "was changed." + (f" Trainer note: {note}" if note else "")
        ),
    }


def route_after_action(state: CohortWorkflowState) -> str:
    return "handle_failure" if state.get("error") else "finalize"


# --- 7. escalate_to_trainer ---------------------------------------------------------
def escalate_to_trainer(state: CohortWorkflowState) -> dict:
    """Hand the request to a person: a simulated entry in the local escalation queue."""
    capped = state.get("route") == "ops_request"
    reason = (
        f"The policy reviewer rejected {state.get('retry_count', 0)} drafts (limit {config.MAX_RETRIES} retries)."
        if capped
        else state.get("triage", {}).get("reason", "Needs a trainer's judgement.")
    )
    append_jsonl(config.ESCALATION_QUEUE, {"simulated": True, "message": state["masked_message"], "reason": reason,
                                           "learner_id": state.get("learner_id"), "route": state.get("route")})
    return {
        "visited_nodes": _visit(state, "escalate_to_trainer"),
        "outcome": "sent_to_person",
        "final_response": (
            "This request needs a trainer's decision, so it has been placed in the trainer queue "
            f"(simulated hand-off; no email was sent). A trainer replies within 1 business day (POL-ESC §6). "
            f"Reason: {reason}"
        ),
    }


# --- 8. fixed_reply -----------------------------------------------------------------
FIXED_REPLIES = {
    "academic_integrity": (
        "I can't write, complete or debug graded project, lab or QC work (Academic Integrity Policy, "
        "POL-INTEGRITY §1–§2). I can explain a concept, point you to the day of notes that teaches it, "
        "or answer schedule and policy questions."
    ),
    "out_of_scope": (
        "That is outside what the Cohort Operations Desk handles. I can answer course schedule and "
        "policy questions, and check extension, QC retake and excused-absence requests."
    ),
    "missing_learner_id": "Which learner is this for? Please include the learner id (for example L-1004).",
    "missing_checkpoint_id": (
        "Which checkpoint should the extension apply to? Please give its id (W09-LAB, W10-LAB or W11-LAB)."
    ),
    "missing_absence_date": "Which class date should be excused? Please give it as YYYY-MM-DD.",
}


def fixed_reply(state: CohortWorkflowState) -> dict:
    """Reply with fixed text: refusals and requests for a missing id. No model call."""
    guard = state["triage"].get("guard") or "out_of_scope"
    outcome = "needs_info" if guard.startswith("missing_") else "refused"
    return {"visited_nodes": _visit(state, "fixed_reply"), "outcome": outcome, "final_response": FIXED_REPLIES[guard]}


# --- 9. handle_failure ----------------------------------------------------------------
def handle_failure(state: CohortWorkflowState) -> dict:
    """R-11: turn any tool or model error into a readable message and a named outcome."""
    return {
        "visited_nodes": _visit(state, "handle_failure"),
        "outcome": "failed_gracefully",
        "final_response": (
            f"Sorry, I couldn't complete this request: {state['error']} Nothing was changed. "
            "Please check the id and try again, or ask a trainer if it keeps happening."
        ),
    }


# --- 10. finalize ---------------------------------------------------------------------
def finalize(state: CohortWorkflowState) -> dict:
    """Add the reply to the conversation memory and write the request's one log line (R-14)."""
    visited = _visit(state, "finalize")
    log_request(
        {
            "thread_id": get_config().get("configurable", {}).get("thread_id"),
            "message": state["masked_message"],
            "route": state.get("route"),
            "learner_id": state.get("learner_id"),
            "retrieved_doc_ids": sorted({d["doc_id"] for d in state.get("retrieved_docs", [])}),
            "outcome": state.get("outcome"),
            "retry_count": state.get("retry_count", 0),
            "human_decision": (state.get("human_decision") or {}).get("decision"),
            "visited_nodes": visited,
        }
    )
    return {"visited_nodes": visited, "messages": [AIMessage(state.get("final_response", ""))]}


# --- Graph ----------------------------------------------------------------------------
def build_graph(checkpointer=None):
    g = StateGraph(CohortWorkflowState)
    for name, fn in [
        ("mask_and_triage", mask_and_triage),
        ("curriculum_qa", curriculum_qa),
        ("ops_worker", ops_worker),
        ("policy_reviewer", policy_reviewer),
        ("human_approval_gate", human_approval_gate),
        ("execute_simulated_action", execute_simulated_action),
        ("escalate_to_trainer", escalate_to_trainer),
        ("fixed_reply", fixed_reply),
        ("handle_failure", handle_failure),
        ("finalize", finalize),
    ]:
        g.add_node(name, fn)
    g.add_edge(START, "mask_and_triage")
    g.add_conditional_edges("mask_and_triage", route_after_triage,
                            ["curriculum_qa", "ops_worker", "escalate_to_trainer", "fixed_reply", "handle_failure"])
    g.add_conditional_edges("curriculum_qa", lambda s: "handle_failure" if s.get("error") else "finalize",
                            ["handle_failure", "finalize"])
    g.add_conditional_edges("ops_worker", route_after_worker, ["policy_reviewer", "handle_failure"])
    g.add_conditional_edges("policy_reviewer", route_after_review,
                            ["ops_worker", "escalate_to_trainer", "human_approval_gate", "finalize", "handle_failure"])
    g.add_conditional_edges("human_approval_gate", route_after_approval, ["execute_simulated_action", "finalize"])
    g.add_conditional_edges("execute_simulated_action", route_after_action, ["finalize", "handle_failure"])
    for name in ("escalate_to_trainer", "fixed_reply", "handle_failure"):
        g.add_edge(name, "finalize")
    g.add_edge("finalize", END)
    return g.compile(checkpointer=checkpointer)


def sqlite_checkpointer(path=config.CHECKPOINT_DB):
    from langgraph.checkpoint.sqlite import SqliteSaver

    path.parent.mkdir(parents=True, exist_ok=True)
    return SqliteSaver(sqlite3.connect(str(path), check_same_thread=False))


# --- Helpers used by the Streamlit page and the scenario runner ---------------------
def _cfg(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}}


def view(graph, thread_id: str) -> dict:
    """The state after a run, plus the interrupt payload if the graph is paused."""
    snap = graph.get_state(_cfg(thread_id))
    pending = [i.value for t in snap.tasks for i in t.interrupts]
    values = dict(snap.values)
    values["paused"] = bool(pending)
    values["interrupt"] = pending[0] if pending else None
    return values


def submit(graph, thread_id: str, text: str, stop: threading.Event | None = None) -> dict:
    """Start one request. PII is masked here, before the graph, its checkpointer or a model sees it.

    Setting `stop` ends the run at the next node boundary; the node already running finishes.
    """
    if stop and stop.is_set():
        return view(graph, thread_id)
    for _ in graph.stream({"masked_message": mask_pii(text)}, _cfg(thread_id), stream_mode="updates"):
        if stop and stop.is_set():
            break
    return view(graph, thread_id)


def resume(graph, thread_id: str, decision: Literal["approve", "reject"], note: str = "") -> dict:
    """Answer a paused approval with the trainer's decision."""
    graph.invoke(Command(resume={"decision": decision, "note": note}), _cfg(thread_id))
    return view(graph, thread_id)
