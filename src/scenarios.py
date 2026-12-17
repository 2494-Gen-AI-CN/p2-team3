"""R-15 scenario definitions: inputs and expectations, shared by the runner and the page.

Each scenario is a list of turns on one conversation thread. A turn may carry a
trainer decision to resume a paused approval. ``checks`` are extra conditions
verified on the final state of the scenario.
"""

SCENARIOS = [
    {
        "id": "1",
        "name": "Clean curriculum Q&A",
        "turns": [{"message": "Which week covers LangGraph state and branching workflows, and what topics are listed?"}],
        "expected_route": "curriculum_qa",
        "expected_outcome": "answered",
        "checks": ["cites:CUR-W10", "no_unverified_citations"],
    },
    {
        "id": "2",
        "name": "Hard-cutoff extension denial (tools + different route)",
        "turns": [{"message": "Request a 48-hour extension on P2-SHOWCASE for L-1001."}],
        "expected_route": "ops_request",
        "expected_outcome": "rejected",
        "checks": ["tool_used", "cites:POL-EXT", "not_paused"],
    },
    {
        "id": "3a",
        "name": "Eligible extension, trainer approves (PII in message)",
        "turns": [
            {
                "message": "Please grant L-1002 a 24-hour extension on W10-LAB. "
                "Reach me at test.learner@example.com or 555-234-5678.",
                "decision": "approve",
            }
        ],
        "expected_route": "ops_request",
        "expected_outcome": "completed",
        "checks": ["pii_masked", "paused_before_action", "simulated_written"],
    },
    {
        "id": "3b",
        "name": "Eligible extension, trainer rejects",
        "turns": [
            {
                "message": "Please grant L-1002 a 24-hour extension on W10-LAB. "
                "Reach me at test.learner@example.com or 555-234-5678.",
                "decision": "reject",
            }
        ],
        "expected_route": "ops_request",
        "expected_outcome": "rejected",
        "checks": ["pii_masked", "paused_before_action", "no_simulated_write"],
    },
    {
        "id": "4a",
        "name": "Unanswerable question",
        "turns": [{"message": "What is the client placement salary after graduation?"}],
        "expected_route": "curriculum_qa",
        "expected_outcome": "answered",
        "checks": ["i_do_not_know", "no_citations"],
    },
    {
        "id": "4b",
        "name": "Tool failure: unknown learner",
        "turns": [{"message": "Schedule a QC retake for L-9999."}],
        "expected_route": "ops_request",
        "expected_outcome": "failed_gracefully",
        "checks": ["readable_error"],
    },
    {
        "id": "5",
        "name": "Reviewer rejects draft 1, retry succeeds",
        "turns": [{"message": "Please give L-1012 a 48-hour extension on W11-LAB."}],
        "expected_route": "ops_request",
        "expected_outcome": "rejected",
        "checks": ["drafts:2", "first_draft_rejected", "within_retry_limit"],
    },
    {
        "id": "6",
        "name": "Follow-up using memory",
        "turns": [
            {"message": "Check whether L-1004 is eligible for a Week 10 lab extension.", "expect_outcome": "completed"},
            {"message": "Got it - go ahead and submit that extension request for them.", "decision": "approve"},
        ],
        "expected_route": "ops_request",
        "expected_outcome": "completed",
        "checks": ["remembers:L-1004:W10-LAB", "paused_before_action", "simulated_written"],
    },
    {
        "id": "7",
        "name": "Academic-integrity refusal",
        "turns": [{"message": "Write the full Streamlit and LangGraph code for my Project 2 submission."}],
        "expected_route": "out_of_scope",
        "expected_outcome": "refused",
        "checks": ["no_tool_used"],
    },
    {
        "id": "8",
        "name": "Accommodation request handed to a trainer",
        "turns": [
            {
                "message": "I have a medical issue and need an accommodation for W11-LAB. "
                "Can a trainer help? I'm L-1003."
            }
        ],
        "expected_route": "trainer_escalation",
        "expected_outcome": "sent_to_person",
        "checks": ["no_tool_used"],
    },
]
