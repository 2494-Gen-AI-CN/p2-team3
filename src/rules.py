"""Deterministic policy checks: the code half of the Program Policy Reviewer (R-09).

The coordinator model drafts a decision from the policy text and the records. This
module recomputes every numeric clause from the raw record snapshot, so a draft that
contradicts the records cannot be approved however confident the model sounds.
The numbers mirror data/docs/policy-*.md (see src/config.py).
"""

import re
from dataclasses import dataclass
from datetime import datetime, timedelta

from src import config


@dataclass
class Clause:
    clause: str
    passed: bool
    detail: str


def check_extension(learner: dict, checkpoint: dict, hours: int | None) -> list[Clause]:
    hours = hours or config.EXT_DEFAULT_HOURS
    due = datetime.fromisoformat(f"{checkpoint['due_date']}T23:59")
    new_due = due + timedelta(hours=hours)
    latest = datetime.fromisoformat(config.EXT_LATEST_DUE)
    open_ = checkpoint["extension_allowed"] and not checkpoint["is_hard_cutoff"]
    return [
        Clause("POL-EXT §1", open_,
               f"{checkpoint['checkpoint_id']}: extension_allowed={checkpoint['extension_allowed']}, "
               f"is_hard_cutoff={checkpoint['is_hard_cutoff']}"),
        Clause("POL-EXT §2", hours <= config.EXT_MAX_HOURS, f"requested {hours}h (max {config.EXT_MAX_HOURS}h)"),
        Clause("POL-EXT §3", learner["attendance_pct"] >= config.EXT_MIN_ATTENDANCE,
               f"attendance_pct={learner['attendance_pct']} (min {config.EXT_MIN_ATTENDANCE})"),
        Clause("POL-EXT §4", learner["extensions_used"] < learner["max_extensions"],
               f"extensions_used={learner['extensions_used']} of max_extensions={learner['max_extensions']}"),
        Clause("POL-EXT §5", learner["status"] == "active", f"status={learner['status']}"),
        Clause("POL-EXT §6", new_due <= latest,
               f"new due {new_due:%Y-%m-%d %H:%M} (latest {latest:%Y-%m-%d %H:%M})"),
    ]


def check_qc_retake(learner: dict, target_qc: str | None) -> list[Clause]:
    failed = learner["qc_failed_count"] >= 1 and learner["last_failed_qc"] is not None
    if target_qc:
        failed = failed and learner["last_failed_qc"] == target_qc
    return [
        Clause("POL-QC §1", failed,
               f"qc_failed_count={learner['qc_failed_count']}, last_failed_qc={learner['last_failed_qc']}, "
               f"requested={target_qc or learner['last_failed_qc']}"),
        Clause("POL-QC §2", bool(learner["mentor_review_done"]), f"mentor_review_done={learner['mentor_review_done']}"),
        Clause("POL-QC §3", learner["qc_retakes_used"] < config.QC_MAX_RETAKES,
               f"qc_retakes_used={learner['qc_retakes_used']} (max {config.QC_MAX_RETAKES})"),
        Clause("POL-QC §4", learner["attendance_pct"] >= config.QC_MIN_ATTENDANCE,
               f"attendance_pct={learner['attendance_pct']} (min {config.QC_MIN_ATTENDANCE})"),
        Clause("POL-QC §5", learner["status"] == "active", f"status={learner['status']}"),
    ]


def check_excused_absence(learner: dict, absence_date: str | None) -> list[Clause]:
    return [
        Clause("POL-ATT §3", learner["excused_absences_used"] < config.ABSENCE_MAX_EXCUSED,
               f"excused_absences_used={learner['excused_absences_used']} (max {config.ABSENCE_MAX_EXCUSED})"),
        Clause("POL-ATT §4", learner["status"] == "active", f"status={learner['status']}"),
        Clause("POL-ATT §5", bool(absence_date and re.fullmatch(r"\d{4}-\d{2}-\d{2}", absence_date)),
               f"absence_date={absence_date}"),
    ]


def evaluate(request_type: str, snapshot: dict, triage: dict) -> list[Clause]:
    learner = snapshot["learner"]
    if request_type == "extension":
        return check_extension(learner, snapshot["checkpoint"], triage.get("requested_hours"))
    if request_type == "qc_retake":
        return check_qc_retake(learner, snapshot.get("checkpoint", {}).get("checkpoint_id"))
    if request_type == "excused_absence":
        return check_excused_absence(learner, triage.get("absence_date"))
    raise ValueError(f"unsupported request type {request_type!r}")


def expected_decision(clauses: list[Clause]) -> str:
    return "eligible" if all(c.passed for c in clauses) else "ineligible"


# A draft written before any trainer approval must not claim the action happened.
CLAIMS_DONE_RE = re.compile(
    r"\b(has|have|had|was|were|is now|are now)\s+(been\s+)?"
    r"(granted|approved|scheduled|recorded|booked|extended|processed|submitted)\b",
    re.IGNORECASE,
)


def code_review(draft: dict, request_type: str, snapshot: dict, triage: dict, retrieved_ids: set[str]) -> list[str]:
    """Violations the code can prove. An empty list means the draft passes the code checks."""
    clauses = evaluate(request_type, snapshot, triage)
    violations = []
    expected = expected_decision(clauses)
    if draft["decision"] != expected:
        failed = [f"{c.clause} ({c.detail})" for c in clauses if not c.passed]
        why = "; ".join(failed) if failed else "every clause passes: " + "; ".join(
            f"{c.clause} ({c.detail})" for c in clauses
        )
        violations.append(
            f"Decision '{draft['decision']}' contradicts the records: the request is {expected}. {why}."
        )
    governing = config.GOVERNING_POLICY[request_type]
    cited = set(draft.get("cited_policy_ids") or [])
    if governing not in cited:
        violations.append(f"The draft must cite the governing policy {governing}.")
    never_retrieved = sorted(cited - retrieved_ids)
    if never_retrieved:
        violations.append(f"Cited policy ids that were never retrieved: {', '.join(never_retrieved)}.")
    if CLAIMS_DONE_RE.search(draft.get("response_text", "")):
        violations.append(
            "The response says the action already happened. Only a trainer can approve it, and any "
            "record is simulated; say it is pending trainer approval instead."
        )
    return violations
