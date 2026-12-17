"""R-08 tools and R-11 failures.

Two read-only tools look up records in data/cohort.db. One side-effect tool appends a
clearly marked simulated entry to logs/simulated_actions.jsonl; the graph only calls it
after a trainer approves (R-10). Every failure is raised as ToolError with a message a
learner can read, so the graph can end at ``failed_gracefully`` instead of a traceback.
"""

import sqlite3
import uuid
from datetime import datetime, timezone

from langchain_core.tools import tool

from src import config
from src.pii import append_jsonl


class ToolError(Exception):
    """A tool failed in a way the user should hear about in plain words."""


def _query_one(sql: str, params: tuple) -> dict | None:
    if not config.DB_PATH.exists():
        raise ToolError("The cohort records database is unavailable right now.")
    try:
        # mode=ro: never create or modify the records file by accident.
        with sqlite3.connect(f"file:{config.DB_PATH}?mode=ro", uri=True) as con:
            con.row_factory = sqlite3.Row
            row = con.execute(sql, params).fetchone()
    except sqlite3.Error as exc:
        raise ToolError("The cohort records database could not be read.") from exc
    return dict(row) if row else None


@tool
def lookup_learner(learner_id: str) -> dict:
    """Read one learner's record (attendance, QC results, extensions, status) by id like L-1001."""
    row = _query_one("SELECT * FROM learners WHERE learner_id = ?", (learner_id,))
    if row is None:
        raise ToolError(f"No learner record was found for {learner_id}.")
    row["mentor_review_done"] = bool(row["mentor_review_done"])
    return row


@tool
def lookup_checkpoint(checkpoint_id: str) -> dict:
    """Read one checkpoint (due date, hard cutoff, extension allowed) by id like W10-LAB."""
    row = _query_one("SELECT * FROM checkpoints WHERE checkpoint_id = ?", (checkpoint_id,))
    if row is None:
        raise ToolError(f"No checkpoint was found with id {checkpoint_id}.")
    row["is_hard_cutoff"] = bool(row["is_hard_cutoff"])
    row["extension_allowed"] = bool(row["extension_allowed"])
    return row


@tool
def apply_simulated_cohort_action(
    action_type: str, learner_id: str, target_id: str, reason: str, approved_by: str = "trainer"
) -> dict:
    """SIMULATED write: record an approved cohort action in a local log. Nothing real changes."""
    if action_type not in config.ACTION_TYPES.values():
        raise ToolError(f"Unknown action type {action_type!r}; nothing was recorded.")
    entry = {
        "simulated": True,
        "action_id": f"SIM-{uuid.uuid4().hex[:8].upper()}",
        "recorded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "action_type": action_type,
        "learner_id": learner_id,
        "target_id": target_id,
        "reason": reason,
        "approved_by": approved_by,
        "note": "[SIMULATED] No LMS, calendar or email system was changed.",
    }
    try:
        append_jsonl(config.SIMULATED_ACTIONS_LOG, entry)
    except OSError as exc:
        raise ToolError("The simulated action could not be written to the local log.") from exc
    return entry


READ_TOOLS = [lookup_learner, lookup_checkpoint]
