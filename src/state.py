"""R-04: the one typed state every node reads and writes, and the schemas the roles fill.

Roles hand each other Pydantic-validated values (stored as plain dicts so the
checkpointer can serialise them), never loose text.
"""

from typing import Annotated, Literal, Optional, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field

Route = Literal["curriculum_qa", "ops_request", "trainer_escalation", "out_of_scope"]
RequestType = Literal["extension", "qc_retake", "excused_absence", "none"]
Outcome = Literal[
    "answered", "completed", "rejected", "sent_to_person", "refused", "needs_info", "failed_gracefully"
]


# --- Role 1: Intake Triage -------------------------------------------------------
class TriageDecision(BaseModel):
    """How the Intake Triage role classifies one learner message."""

    route: Route = Field(
        description=(
            "curriculum_qa: a general question about the program (schedule, topics, projects, QCs, "
            "graduation, careers, how a policy works) with no specific learner record. "
            "ops_request: a request about a specific learner's extension, QC retake or excused "
            "absence, including checking their eligibility. "
            "trainer_escalation: accommodations, medical or personal circumstances, appeals, "
            "complaints, policy exceptions, or asking for a human trainer. "
            "out_of_scope: anything unrelated to the training program, and requests to write graded "
            "project, lab or QC work."
        )
    )
    request_type: RequestType = Field(
        description="For ops_request: extension, qc_retake or excused_absence. Otherwise none."
    )
    learner_id: Optional[str] = Field(
        default=None, description="Learner id like L-1004 if the message or conversation names one."
    )
    checkpoint_id: Optional[str] = Field(
        default=None,
        description=(
            "Checkpoint id if named or clearly implied: W09-LAB, W10-LAB, W11-LAB, P2-PR-REVIEW, "
            "P1-SHOWCASE, P2-SHOWCASE, QC3, QC4, QC5. 'Week 10 lab' means W10-LAB."
        ),
    )
    requested_hours: Optional[int] = Field(
        default=None, description="For an extension: the number of hours asked for, if stated."
    )
    absence_date: Optional[str] = Field(
        default=None, description="For an excused absence: the class date as YYYY-MM-DD, if stated."
    )
    wants_action: bool = Field(
        description=(
            "True if the learner asks to grant, submit, schedule or record something. "
            "False if they only ask whether someone is eligible."
        )
    )
    reason: str = Field(description="One short sentence explaining the route.")


# --- Role 2: Cohort Operations Coordinator ------------------------------------------
class ClauseCheck(BaseModel):
    clause: str = Field(description="Policy clause id, like 'POL-EXT §3'.")
    record_value: str = Field(description="The value from the learner or checkpoint record that the clause tests.")
    passed: bool = Field(description="True if the record meets the clause.")


class OpsDraft(BaseModel):
    """The coordinator's draft decision on one operational request."""

    decision: Literal["eligible", "ineligible"] = Field(
        description="eligible only if every clause of the governing policy passes."
    )
    clause_checks: list[ClauseCheck] = Field(description="One entry per eligibility clause checked.")
    response_text: str = Field(
        description=(
            "2-4 sentences to the learner: the decision, the deciding facts and clause ids. "
            "Never say anything was granted, scheduled, submitted or recorded."
        )
    )
    cited_policy_ids: list[str] = Field(description="Policy doc ids used, like POL-EXT.")


# --- Role 3: Program Policy Reviewer -------------------------------------------------
class ReviewVerdict(BaseModel):
    """The reviewer model's checklist on a draft's wording. Code turns it into approve/reject."""

    response_matches_decision: bool = Field(
        description="True if response_text tells the learner the same decision as the decision field."
    )
    names_deciding_facts: bool = Field(
        description=(
            "True if response_text names the record facts or clause ids behind the decision "
            "(for an ineligible decision: at least one failed clause)."
        )
    )
    violations: list[str] = Field(default_factory=list, description="Each problem found; empty if none.")
    feedback: str = Field(default="", description="What the coordinator must fix; empty if nothing.")


class CohortWorkflowState(TypedDict, total=False):
    # Conversation memory (R-12): masked messages, kept per thread by the checkpointer.
    messages: Annotated[list[AnyMessage], add_messages]
    # Intake
    masked_message: str
    triage: dict  # TriageDecision
    route: Route
    request_type: RequestType
    learner_id: Optional[str]
    target_checkpoint: Optional[str]  # 'checkpoint_id' is reserved by LangGraph
    # Retrieval and records
    retrieved_docs: list[dict]  # [{doc_id, chunk_id, doc_type, week, title, section, url, text}]
    record_snapshot: dict  # raw tool output: {"learner": {...}, "checkpoint": {...}}
    # Draft / review loop (R-09)
    draft: Optional[dict]  # OpsDraft
    review_verdict: Optional[dict]  # ReviewVerdict + code_violations
    review_history: list[dict]
    retry_count: int
    max_retries: int
    # Human approval (R-10)
    pending_action: Optional[dict]
    human_decision: Optional[dict]
    action_result: Optional[dict]
    # Reply
    final_response: str
    citations: list[dict]
    unverified_citations: list[str]
    outcome: Optional[Outcome]
    visited_nodes: list[str]
    error: Optional[str]
