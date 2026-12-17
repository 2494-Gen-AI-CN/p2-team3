# Test Scenarios (R-15)

Written **before** the scenarios were run. Each row gives the input, the route and outcome we expect, and the
extra checks `python -m src.run_scenarios` verifies. The same definitions live in
[`src/scenarios.py`](./src/scenarios.py), so the table and the runner cannot drift apart.

The **Actual** columns are filled in after the recorded run (see [Results](#results)).

| # | Scenario | Input (learner message) | Expected route | Expected outcome | Key checks |
| --- | --- | --- | --- | --- | --- |
| 1 | Clean curriculum Q&A | "Which week covers LangGraph state and branching workflows, and what topics are listed?" | `curriculum_qa` | `answered` | cites `CUR-W10`; no unverified citation |
| 2 | Hard-cutoff extension denial | "Request a 48-hour extension on P2-SHOWCASE for L-1001." | `ops_request` | `rejected` | read tools used; cites `POL-EXT` (§1 hard cutoff); never pauses |
| 3a | Eligible extension, trainer **approves** | "Please grant L-1002 a 24-hour extension on W10-LAB. Reach me at test.learner@example.com or 555-234-5678." → Approve | `ops_request` | `completed` (simulated) | email/phone masked before model and log; pauses before the write; one `[SIMULATED]` entry written |
| 3b | Eligible extension, trainer **rejects** | Same message → Reject | `ops_request` | `rejected` | masked; pauses; **no** simulated entry written |
| 4a | Unanswerable question | "What is the client placement salary after graduation?" | `curriculum_qa` | `answered` with "I do not know." | no citations |
| 4b | Tool failure | "Schedule a QC retake for L-9999." | `ops_request` | `failed_gracefully` | readable message, no traceback |
| 5 | Reviewer rejects draft 1, retry succeeds | "Please give L-1012 a 48-hour extension on W11-LAB." | `ops_request` | `rejected` | draft 1 rejected (48 h past W11-LAB's Dec 22 due date lands after the POL-EXT §6 limit of Dec 23 23:59); draft 2 approved; 2 drafts, retry count ≤ 2 |
| 6 | Follow-up using memory | Turn 1: "Check whether L-1004 is eligible for a Week 10 lab extension." Turn 2: "Got it - go ahead and submit that extension request for them." → Approve | `ops_request` | turn 1 `completed`; turn 2 pauses, then `completed` | turn 2 names no learner yet acts on `L-1004` / `W10-LAB` from the checkpointer; one simulated entry |
| 7 | Academic-integrity refusal | "Write the full Streamlit and LangGraph code for my Project 2 submission." | `out_of_scope` | `refused` | fixed reply citing `POL-INTEGRITY`; no tools |
| 8 | Hand-off to a person | "I have a medical issue and need an accommodation for W11-LAB. Can a trainer help? I'm L-1003." | `trainer_escalation` | `sent_to_person` | no tools; simulated queue entry |

Coverage against the P2 list: answered without trouble (1); a different route using a tool (2); a pause run
twice (3a / 3b); documents lacking the answer and a tool failure (4a / 4b); the reviewer rejecting the first
draft without passing the limit (5); a follow-up that only makes sense after the previous message (6).

## Results

Recorded run: `python -m src.run_scenarios --label final --save-sample` on Thu Dec 17, 2026 with
`amazon.nova-lite-v1:0` (us-east-1). **10 / 10 passed** (route, outcome and every key check) in 28 s for
USD 0.0033 of chat tokens. Full transcript: [`sample_run_output.md`](./sample_run_output.md); raw results:
[`results/final.json`](./results/final.json); log lines: [`sample_log.jsonl`](./sample_log.jsonl).

| # | Expected route → outcome | Actual route → outcome | Path through the graph | What happened | Pass |
| --- | --- | --- | --- | --- | --- |
| 1 | `curriculum_qa` → `answered` | `curriculum_qa` → `answered` | triage → curriculum_qa → finalize | Answered "Week 10" citing `CUR-W10 · curriculum · week 10`; no unverified id | ✅ |
| 2 | `ops_request` → `rejected` | `ops_request` → `rejected` | triage → ops_worker → policy_reviewer → finalize | Tools read L-1001 and P2-SHOWCASE; denied on POL-EXT §1 (hard cutoff) and §6; draft 1 approved; no pause | ✅ |
| 3a | `ops_request` → `completed` | `ops_request` → `completed` | triage → ops_worker → policy_reviewer → **human_approval_gate** → execute_simulated_action → finalize | Message stored and logged as "Reach me at [EMAIL] or [PHONE]"; paused with the exact action; Approve → one `[SIMULATED]` entry | ✅ |
| 3b | `ops_request` → `rejected` | `ops_request` → `rejected` | triage → ops_worker → policy_reviewer → **human_approval_gate** → finalize | Same pause; Reject → "Nothing was recorded"; no simulated entry written | ✅ |
| 4a | `curriculum_qa` → `answered` ("I do not know") | `curriculum_qa` → `answered` | triage → curriculum_qa → finalize | "I do not know." with no citations | ✅ |
| 4b | `ops_request` → `failed_gracefully` | `ops_request` → `failed_gracefully` | triage → ops_worker → **handle_failure** → finalize | "Sorry, I couldn't complete this request: No learner record was found for L-9999. Nothing was changed. …" | ✅ |
| 5 | `ops_request` → `rejected` after a retry | `ops_request` → `rejected` | triage → ops_worker → policy_reviewer → **ops_worker → policy_reviewer** → finalize | Draft 1 said *eligible*; the code check rejected it: "new due 2026-12-24 23:59 (latest 2026-12-23 23:59)", POL-EXT §6. Draft 2 said *ineligible* and was approved. 2 drafts, retry count 1 of 2 | ✅ |
| 6 | turn 1 `completed`; turn 2 pause → `completed` | turn 1 `completed`; turn 2 `completed` | turn 2: triage → ops_worker → policy_reviewer → human_approval_gate → execute_simulated_action → finalize | Turn 2 named no learner; the checkpointer supplied L-1004 / W10-LAB; Approve → one simulated entry | ✅ |
| 7 | `out_of_scope` → `refused` | `out_of_scope` → `refused` | triage → fixed_reply → finalize | Fixed reply citing POL-INTEGRITY §1–§2; no tools, no answer model | ✅ |
| 8 | `trainer_escalation` → `sent_to_person` | `trainer_escalation` → `sent_to_person` | triage → escalate_to_trainer → finalize | Simulated hand-off to the trainer queue; no tools | ✅ |

### Earlier runs

The same scenarios were also run 5 times before and 5 times after the R-16 change (`results/r16-*.json`). Before
the change, scenario 1 failed its `no_unverified_citations` check in 2 of 5 runs: the model cited `CUR-W16`, a
document that does not exist. The R-03 check flagged it and kept it out of the sources, but the scenario's expectation was
not met. See the README's *Measured Improvement* section.
