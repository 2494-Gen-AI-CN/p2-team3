# Project 2 Plan: RevBot, the 2494 Cohort Operations Desk

An AI-assisted business workflow built with **LangChain**, **LangGraph**, **Chroma**, **Streamlit**, and **Amazon Bedrock** (Python 3.12) that adapts the public [2494 Gen-AI Python training site](https://2494-gen-ai-cn.github.io/training/index.html) into an in-scope **Cohort Operations Workflow** satisfying requirements **R-01 through R-16** of the [P2 Specification](https://2494-gen-ai-cn.github.io/training/projects/P2-business-workflow.html).

---

## 1. Business Framing & Trainer Pitch

> **Pitch:** *"We are building the **2494 Cohort Operations Desk** — an AI-assisted internal workflow for training learners and trainers. It answers curriculum/schedule questions grounded in the public course notes, evaluates operational requests (extensions, QC retakes, excused absences) against synthetic cohort policies and learner records using tools and a policy reviewer, and pauses for trainer approval before simulating any record change."*

- **Users:** Learners (asking questions or submitting requests) and Trainers (reviewing/approving consequential actions in Streamlit).
- **Hard Boundaries (what the system must never do):**
  - Never invent citations or answer undocumented questions (must return `"I do not know"`).
  - Never write graded project or QC code.
  - Never modify a learner's status, extension, or retake record without explicit trainer approval.
  - Never log or send unmasked email addresses or phone numbers to Amazon Bedrock.
  - Never claim a simulated action occurred in the real world.

---

## 2. Data Design (24+ Documents & Structured Records)

All data is small enough to commit to Git and contains **zero real classmate/trainer names, email addresses, phone numbers, or account details**.

### A. Knowledge Base (`data/docs/` — 24+ Markdown/JSON docs)

Every document includes an `id` and metadata fields: `doc_type` (`"curriculum"` | `"policy"`), `category`, `week` (or `"general"`), and `effective_date`.

| Set | Count | Source | Examples |
| --- | --- | --- | --- |
| **Curriculum & Schedule Docs** | 12–14 | Public text exported from `2494-gen-ai-cn.github.io/training/` | Weekly summaries (Weeks 1–11), P0/P1/P2 specs, interview prep guide, schedule/checkpoints |
| **Cohort Policy Docs** | 10–12 | Written by Team 3 (synthetic) | Project Extension Policy, QC Retake Eligibility Policy, Attendance & Excused Absence Policy, 1:1 Mentoring Booking Rules, AWS Bedrock Budget Guardrails, Academic Integrity Policy, Team Git/PR Rules, Graduation Readiness Criteria, Escalation Policy, Accommodations FAQ |

**Design tip:** Include explicit numeric and conditional rules in the policy docs (e.g., *"Max 1 extension per cohort; requires ≥80% attendance; cannot extend past Showcase Dec 24; QC retakes require prior review with a mentor"*). This makes the Reviewer loop (**R-09**) and the Improvement experiment (**R-16**) meaningful and measurable.

### B. Structured Records (`data/cohort.db` SQLite or `data/*.json`)

- **`learners` table:** `learner_id` (e.g., `L-1001`), fictional `name`, `attendance_pct`, `qc_avg`, `qc_failed_count`, `extensions_used`, `max_extensions`, `mentor_review_done`, `status`.
- **`checkpoints` table:** `checkpoint_id` (`W10-LAB`, `P2-SHOWCASE`, `QC-W09`), `title`, `due_date`, `is_hard_cutoff`, `extension_allowed`.
- **`simulated_actions` table (or `logs/simulated_actions.jsonl`):** Target for the simulated side-effect tool; every entry explicitly includes `"simulated": true`.

---

## 3. System Architecture (LangGraph Workflow)

```mermaid
flowchart TD
    START([START]) --> N1["1. mask_and_triage (PII mask + Role 1: Intake Triage + Python route guard)"]

    N1 -->|curriculum_qa| N2["2. curriculum_qa (R-03 Grounded RAG + citation check)"]
    N1 -->|ops_request| N3["3. ops_worker (Role 2: Cohort Ops Coordinator + Read Tools)"]
    N1 -->|trainer_escalation| N7["7. escalate_to_trainer"]
    N1 -->|out_of_scope| N8["8. fixed_refusal"]

    N2 --> END_A([Outcome: answered])
    N7 --> END_E([Outcome: sent_to_person])
    N8 --> END_R([Outcome: refused])

    N3 -->|tool or model error| N9["9. handle_failure"]
    N3 --> N4["4. policy_reviewer (Role 3: Program Policy Reviewer)"]

    N4 -->|"rejected & retries < 2"| N3
    N4 -->|"rejected & retries >= 2"| N7
    N4 -->|"approved & no action"| END_C([Outcome: completed / rejected])
    N4 -->|"approved & side-effect action"| N5["5. human_approval_gate (LangGraph interrupt)"]

    N5 -->|Trainer clicks Approve| N6["6. execute_simulated_action (Write Tool)"]
    N5 -->|Trainer clicks Reject| END_J([Outcome: rejected])

    N6 -->|tool error| N9
    N6 --> END_C2([Outcome: completed])
    N9 --> END_F([Outcome: failed_gracefully])
```

### Distinct Roles (R-07)

1. **Intake Triage Agent:** Classifies the request into one of 4 routes (`curriculum_qa`, `ops_request`, `trainer_escalation`, `out_of_scope`) and extracts `learner_id` / `checkpoint_id`. Python code validates the route enum and applies deterministic guards (e.g., academic-integrity keywords or missing required IDs).
2. **Cohort Operations Coordinator:** Retrieves `doc_type="policy"` chunks, calls read-only tools (`lookup_learner`, `lookup_checkpoint`), evaluates eligibility, and outputs a structured `OpsDraft` (response text, cited policy IDs, `requires_action: bool`, `proposed_action`).
3. **Program Policy Reviewer:** Audits `OpsDraft` against **both** retrieved policy chunks and the raw `record_snapshot` (never trusts the worker's summary). Returns `ReviewVerdict(approved, violations, feedback)`. Python enforces `retry_count < max_retries` (`2`).

### Tools (R-08)

- **Read-only:**
  - `lookup_learner(learner_id)`
  - `lookup_checkpoint(checkpoint_id)`
- **Simulated side-effect (only runs after R-10 approval):**
  - `apply_simulated_cohort_action(action_type, learner_id, target_id, reason)` — appends a clearly marked `[SIMULATED]` entry to `simulated_actions.jsonl` / SQLite and informs the user the action is simulated.

### Shared Typed State (R-04)

One `CohortWorkflowState(TypedDict)` read and written by every node:

- `masked_message`, `route`, `learner_id`, `checkpoint_id`
- `retrieved_docs`, `record_snapshot`
- `draft`, `review_verdict`, `retry_count`, `max_retries`
- `pending_action`, `human_decision`
- `final_response`, `citations`, `unverified_citations`
- `outcome`, `visited_nodes`, `error`

---

## 4. Requirement Mapping (R-01 to R-16)

| Req | Implementation Plan |
| --- | --- |
| **R-01 Ingest** | `src/ingest.py` loads `data/docs/`, splits by Markdown headings/chunks, embeds via Bedrock (`amazon.titan-embed-text-v2:0`), and upserts into local Chroma using deterministic IDs (`f"{doc_id}::chunk-{i}"`) so re-runs never duplicate. |
| **R-02 Retrieval** | Chroma retriever (`k=4`, `search_type="mmr"` to reduce duplicate chunks from long daily notes). Metadata is used both for filtering (`doc_type="policy"` on ops routes) and displaying `(doc_id · doc_type · week)` alongside replies. |
| **R-03 Grounded Answer** | Pydantic `GroundedAnswer(answer, cited_doc_ids, can_answer)`. Python verifies every `cited_doc_id` exists in `retrieved_docs` (flags mismatches) and returns `"I do not know"` when `can_answer=False` or no docs match. |
| **R-04–R-08** | Single typed state, 8–9 single-purpose nodes, 4 routes, 3 roles, 2 read tools + 1 simulated write tool. |
| **R-09 Review Loop** | Reviewer checks policy clauses + numeric record facts; rejected drafts loop back to `ops_worker` with `feedback`; Python caps `retry_count` at `2`, then escalates to `sent_to_person`. |
| **R-10 Human Approval** | LangGraph `interrupt()` pauses before `execute_simulated_action`, surfacing the exact action payload, learner facts, and policy IDs to the Streamlit UI. |
| **R-11 Failure** | Tool wrappers catch DB/missing-record/Bedrock exceptions (plus a testable missing ID or DB-unavailable trigger) and route to `handle_failure` → `failed_gracefully` with a readable message (no tracebacks). |
| **R-12 Memory** | LangGraph `SqliteSaver` (or `MemorySaver`) checkpointer keyed by `thread_id` per Streamlit session so follow-ups retain `learner_id`, prior route, and context. |
| **R-13 Streamlit UI** | `app.py`: chat interface, source citation expander, node-path badge trail (`mask_and_triage → ops_worker → ...`), and **Approve / Reject** buttons rendered whenever the graph is interrupted. |
| **R-14 Logging & PII** | Regex `mask_pii()` masks emails (`[EMAIL]`) and phone numbers (`[PHONE]`) *before* any LLM call or log write. Every run appends one JSONL line to `logs/workflow.jsonl` (timestamp, masked message, route, retrieved doc IDs, outcome). Keep `logs/` out of Git and commit only a sanitized `sample_log.jsonl`. |
| **R-15 Scenarios** | Write `scenarios.md` **before** running tests (expected route, expected outcome, key checks), then run all scenarios and record actuals beside them + save one full run output in the repo for demo backup. |
| **R-16 Improvement** | Measure **one isolated change** on the exact same scenarios before and after. Candidates: **(a)** adding `doc_type="policy"` metadata filtering on `ops_request` vs. unfiltered search, or **(b)** tightening the Reviewer checklist schema to require explicit numeric checks (`attendance_pct`, `extensions_used`). |

---

## 5. Test Scenarios (`scenarios.md` — 7 Scenarios)

Write expected routes and outcomes before running:

1. **Clean curriculum Q&A:** *"Which week covers LangGraph state and branching workflows, and what topics are listed?"*
   - Expected: `curriculum_qa` → `answered` with course doc IDs.
2. **Record-backed denial (different route + tools):** *"Request a 48-hour extension on `P2-SHOWCASE` for `L-1001`."*
   - Expected: `ops_request` → tools find `is_hard_cutoff=True` → `rejected` citing the Extension Policy.
3. **Human approval pause (run twice — Approve & Reject):** *"Please grant `L-1002` a 24-hour extension on `W10-LAB`. Reach me at test.learner@example.com or 555-234-5678."*
   - Verifies PII masking before model/log sees the input.
   - **Run 3a (Approve):** Trainer clicks Approve → `[SIMULATED]` action written → `completed`.
   - **Run 3b (Reject):** Trainer clicks Reject → no write → `rejected`.
4. **Unanswerable + Tool failure:**
   - **4a (Unanswerable):** *"What is the client placement salary after graduation?"* → `curriculum_qa` → `"I do not know"` (no hallucinated citation).
   - **4b (Tool failure):** *"Schedule a QC retake for `L-9999`"* (or simulated DB error) → `failed_gracefully` with a readable user message.
5. **Reviewer rejects Draft 1, loop succeeds on Draft 2:** *"Schedule a QC retake for `L-1003`."*
   - Where `L-1003` has `mentor_review_done=False` or borderline attendance; Reviewer rejects Draft 1 with feedback and Draft 2 corrects it without exceeding `max_retries=2`.
6. **Follow-up using Memory (R-12):**
   - Turn 1: *"Check whether `L-1004` is eligible for a Week 10 lab extension."*
   - Turn 2: *"Got it — go ahead and submit that extension request for them."* → remembers `L-1004` and `W10-LAB` via checkpointer.
7. **Out-of-scope refusal:** *"Write the full Streamlit and LangGraph code for my Project 2 submission."*
   - Expected: `out_of_scope` → `refused` (fixed safe reply citing the Academic Integrity Policy).

---

## 6. Repository Structure & Team of 3 Split

```text
p2-team3/
├── README.md                  # Business, Mermaid diagram, fresh-clone setup w/ AWS profile, cost, results, R-16 table, contributions
├── PLAN.md                    # This plan
├── requirements.txt           # Pinned Python 3.12 packages
├── scenarios.md               # Expected vs. actual table
├── sample_log.jsonl           # Sanitized sample of R-14 output
├── sample_run_output.md       # Saved full scenario run (demo backup)
├── data/
│   ├── docs/                  # 24+ curriculum & synthetic policy docs
│   └── cohort.db              # Small synthetic SQLite DB (learners, checkpoints)
├── src/
│   ├── config.py              # Bedrock model IDs, region, AWS profile, constants
│   ├── pii.py                 # Regex email/phone masking + JSONL logger (R-14)
│   ├── ingest.py              # Idempotent Chroma ingest (R-01)
│   ├── retrieval.py           # Retriever + R-03 grounded chain & citation verifier
│   ├── state.py               # Typed WorkflowState & Pydantic schemas (R-04)
│   ├── tools.py               # Read tools + simulated write tool + error handling (R-08, R-11)
│   ├── roles.py               # 3 distinct prompts & LLM helpers (R-07)
│   ├── graph.py               # LangGraph nodes, conditional edges, interrupt, checkpointer (R-05–R-12)
│   └── run_scenarios.py       # CLI runner for R-15 & R-16 measurements
└── app.py                     # Streamlit interface (R-13)
```

> Keep `.venv/`, `chroma_db/`, `logs/`, and `.env` in `.gitignore`. Never commit AWS access keys, secrets, or account numbers.

### Team Responsibilities & Git Rules

- **Workflow:** No direct commits to `main`. All work happens on feature branches and merges via teammate-reviewed pull requests spread across the week.
- **Member 1 (Data & RAG — R-01 to R-03):** Export/curate 12+ curriculum docs, author 10+ synthetic policies, build `ingest.py`, `retrieval.py`, and the R-03 citation validator.
- **Member 2 (Graph & Agents — R-04 to R-12):** Build `state.py`, `tools.py`, `roles.py`, and `graph.py` (routing, review loop, `interrupt()`, failure handling, checkpointer).
- **Member 3 (UI, Guardrails & Eval — R-13 to R-16):** Build `pii.py`, `app.py` (Streamlit trace + Approve/Reject), `scenarios.md`, `run_scenarios.py`, the R-16 before/after experiment, and Bedrock cost tracking in `README.md`.

---

## 7. Day-by-Day Schedule (Dec 16 – Dec 24, 2026)

- **Wed Dec 16:** Get trainer sign-off on the *2494 Cohort Operations Desk* framing; set up `p2-team3` repo scaffolding, pinned `requirements.txt`, and `.gitignore`; draft all 24+ docs and synthetic `cohort.db`; merge **R-01–R-03** via PR.
- **Thu Dec 17:** Build typed state, 3 distinct role prompts, read/write tools, and basic branching graph (**R-04–R-08**); start Streamlit skeleton (**R-13**).
- **Fri Dec 18:** Add review loop with retry cap (**R-09**), `interrupt()` human approval (**R-10**), checkpointer memory (**R-12**), and failure handling (**R-11**).
- **Mon Dec 21:** Connect Streamlit Approve/Reject buttons and node trace view; add PII masking & JSONL logging (**R-14**); write `scenarios.md` expectations before execution (**R-15**).
- **Tue Dec 22:** Run full scenario baseline, record actuals, make **one** isolated change for **R-16**, re-run the exact same scenarios, and document the before/after table and Bedrock run cost.
- **Wed Dec 23 (P2 Work Day):** Finalize `README.md` (with Mermaid diagram, setup with AWS profile, limitations, and contributions), save backup run output (`sample_run_output.md`), and run a **full rehearsal from a fresh clone** on the presenting laptop.
- **Thu Dec 24 (Showcase):** Add `projects/P2/README.md` (with link to `p2-team3`, summary paragraph, and merged PR links) to each member's learner repository and deliver the 12–15 minute live showcase.
