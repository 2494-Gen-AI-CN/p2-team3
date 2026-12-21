"""R-07: three roles with different jobs, prompts and output schemas.

1. Intake Triage            -> TriageDecision  (where should this request go?)
2. Cohort Ops Coordinator   -> OpsDraft        (what does policy say about this learner's request?)
3. Program Policy Reviewer  -> ReviewVerdict   (does the draft's wording match its decision and the records?)
                               plus src/rules.py, which re-checks every numeric clause in code

Each role only proposes. src/graph.py and src/rules.py decide what happens next.
"""

import json

from langchain_core.messages import AnyMessage
from langchain_core.prompts import ChatPromptTemplate

from src.llm import structured
from src.retrieval import format_context
from src.state import OpsDraft, ReviewVerdict, TriageDecision

# --- Role 1: Intake Triage -------------------------------------------------------
TRIAGE_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are the Intake Triage agent of the 2494 Cohort Operations Desk, which serves learners "
            "and trainers of a Gen-AI Python training cohort. Classify the latest learner message and "
            "extract its fields. You never answer the request yourself.\n\n"
            "Routes:\n"
            "- curriculum_qa: any general question about the program: the course schedule, weeks, "
            "topics, projects, QCs, graduation, careers, or how a cohort policy works, without acting on "
            "a specific learner. Also where to find or do something for the course: timesheets and logging "
            "hours, RevOps, RevPro, the feedback form, repositories, notes, or any course link, even when "
            "phrased as a need (\"I need to submit my timesheet\"). Use it even if you doubt the documents hold the answer; the answer step "
            "will say it does not know.\n"
            "- ops_request: a request about a specific learner's extension, QC retake or excused absence, "
            "including only checking their eligibility.\n"
            "- trainer_escalation: accommodations, medical or personal circumstances, appeals, complaints, "
            "requests for a policy exception, or asking to speak to a trainer.\n"
            "- out_of_scope: anything unrelated to the training program (weather, shopping, general "
            "trivia), and any request to write, finish or debug graded project, lab or QC work.\n\n"
            "Follow-ups: if the latest message refers to an earlier one (\"that request\", \"them\", "
            "\"go ahead\"), use the conversation so far to fill learner_id, checkpoint_id and "
            "request_type.\n"
            "Previous turn's fields: learner_id={prev_learner_id}, checkpoint_id={prev_checkpoint_id}, "
            "request_type={prev_request_type}.\n\n"
            "Conversation so far (oldest first):\n{history}",
        ),
        ("human", "Latest message: {message}"),
    ]
)


def triage(message: str, history: list[AnyMessage], prev: dict) -> TriageDecision:
    lines = [f"{m.type}: {m.content}" for m in history[-6:]]
    return (TRIAGE_PROMPT | structured(TriageDecision)).invoke(
        {
            "message": message,
            "history": "\n".join(lines) or "(none)",
            "prev_learner_id": prev.get("learner_id"),
            "prev_checkpoint_id": prev.get("target_checkpoint"),
            "prev_request_type": prev.get("request_type"),
        }
    )


# --- Role 2: Cohort Operations Coordinator -------------------------------------------
COORDINATOR_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are the Cohort Operations Coordinator. You decide whether a learner's operational "
            "request meets the cohort policy, using ONLY the policy text and the records below.\n"
            "Steps:\n"
            "1. Find every eligibility clause of the governing policy (clauses look like 'POL-EXT §3').\n"
            "2. For each clause, read the matching value from the records and decide pass or fail. "
            "Compare numbers exactly; do not round.\n"
            "3. decision is 'eligible' only if every clause passes.\n"
            "4. Write response_text for the learner: the decision, the deciding facts, the clause ids. "
            "{mode_instruction} Never say anything was granted, scheduled, submitted or recorded.\n"
            "5. List the policy doc ids you used in cited_policy_ids.\n\n"
            "Policy text:\n{policy_context}\n\n"
            "Records (from the lookup tools):\n{records}",
        ),
        (
            "human",
            "Request type: {request_type}\nRequest details: {details}\nLearner message: {message}"
            "{feedback_block}",
        ),
    ]
)


def coordinate(
    message: str,
    request_type: str,
    details: dict,
    policy_docs: list[dict],
    snapshot: dict,
    previous_draft: dict | None = None,
    feedback: str | None = None,
) -> OpsDraft:
    feedback_block = ""
    if previous_draft and feedback:
        feedback_block = (
            "\n\nYour previous draft was REJECTED by the Program Policy Reviewer.\n"
            f"Previous draft: {json.dumps(previous_draft)}\n"
            f"Reviewer feedback: {feedback}\n"
            "Write a corrected draft that fixes every point."
        )
    return (COORDINATOR_PROMPT | structured(OpsDraft)).invoke(
        {
            "policy_context": format_context(policy_docs),
            "records": json.dumps(snapshot, indent=2),
            "request_type": request_type,
            "details": json.dumps(details),
            "message": message,
            "feedback_block": feedback_block,
            "mode_instruction": (
                "The learner asked to act on it: if eligible, say it now goes to a trainer for approval."
                if details.get("wants_action")
                else "The learner only asked whether they are eligible: if eligible, say they may ask the "
                "desk to submit the request, which a trainer then approves."
            ),
        }
    )


# --- Role 3: Program Policy Reviewer ----------------------------------------------
REVIEWER_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are the Program Policy Reviewer. A coordinator drafted a reply to a learner. The "
            "record numbers and each clause are re-checked by code separately; your job is to audit the "
            "WORDING of response_text against the draft's decision, the policy text and the raw records. "
            "(Claims that an action already happened are also caught by code.)\n"
            "Answer the checklist:\n"
            "- response_matches_decision: does response_text give the learner the same decision as the "
            "decision field ('{decision}')?\n"
            "- names_deciding_facts: does response_text name the facts or clause ids behind the decision? "
            "For an ineligible decision it must name at least one failed clause or fact.\n"
            "Only list a violation you can quote from response_text. If the checklist passes, leave "
            "violations and feedback empty.\n\n"
            "Policy text:\n{policy_context}\n\n"
            "Raw records:\n{records}",
        ),
        ("human", "Request type: {request_type}\nRequest details: {details}\nDraft to review:\n{draft}"),
    ]
)


def review(draft: dict, request_type: str, details: dict, policy_docs: list[dict], snapshot: dict) -> ReviewVerdict:
    return (REVIEWER_PROMPT | structured(ReviewVerdict)).invoke(
        {
            "policy_context": format_context(policy_docs),
            "records": json.dumps(snapshot, indent=2),
            "request_type": request_type,
            "details": json.dumps(details),
            "draft": json.dumps(draft, indent=2),
            "decision": draft["decision"],
        }
    )
