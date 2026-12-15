# 2494 Cohort Operations Desk (`p2-team3`)

An AI-assisted business workflow built with **LangChain**, **LangGraph**, **Chroma**, **Streamlit**, and **Amazon Bedrock** for Project 2 of the 2494 Gen-AI Python training program.

## Business & Users

- **Business:** 2494 Cohort Operations Desk — handles curriculum/schedule Q&A and learner operational requests (project/lab extensions, QC retakes, and excused absences) under explicit program policies.
- **Users:** **Learners** submitting questions or operational requests, and **Trainers** reviewing and approving consequential actions before they execute.
- **Guardrails:** Grounded answers only (`"I do not know"` when unsupported), academic-integrity refusals, email/phone PII masking prior to any model call or log write, capped review retries, and mandatory human approval before any simulated write tool runs.

> Full design and implementation plan: [PLAN.md](./PLAN.md)

## Workflow Graph

```mermaid
flowchart TD
    START([START]) --> N1["mask_and_triage (PII mask + Intake Triage + route guard)"]
    N1 -->|curriculum_qa| N2["curriculum_qa (Grounded RAG + citation check)"]
    N1 -->|ops_request| N3["ops_worker (Cohort Ops Coordinator + Read Tools)"]
    N1 -->|trainer_escalation| N7["escalate_to_trainer"]
    N1 -->|out_of_scope| N8["fixed_refusal"]

    N2 --> END_A([answered])
    N7 --> END_E([sent_to_person])
    N8 --> END_R([refused])

    N3 -->|tool or model error| N9["handle_failure"]
    N3 --> N4["policy_reviewer (Program Policy Reviewer)"]

    N4 -->|"rejected & retries < 2"| N3
    N4 -->|"rejected & retries >= 2"| N7
    N4 -->|"approved & no action"| END_C([completed / rejected])
    N4 -->|"approved & action needed"| N5["human_approval_gate (interrupt)"]

    N5 -->|Approve| N6["execute_simulated_action (Simulated Write Tool)"]
    N5 -->|Reject| END_J([rejected])
    N6 -->|tool error| N9
    N6 --> END_C2([completed])
    N9 --> END_F([failed_gracefully])
```

## Data Sources

- **Curriculum & schedule docs (`data/docs/`):** Derived from public pages on `https://2494-gen-ai-cn.github.io/training/`.
- **Cohort policy docs & structured records (`data/docs/`, `data/cohort.db`):** Synthetically written by Team 3. No real person's name, email, phone number, or account details are stored in this repository.

## Models, Region & Cost

- **AWS Region:** `us-east-1` *(update if different)*
- **Chat Model:** *TBD (low-cost Bedrock model ID)*
- **Embedding Model:** `amazon.titan-embed-text-v2:0` *(update if different)*
- **Estimated Cost per Full Scenario Run:** *TBD (measured after running `scenarios.md`)*

## Setup & Running from a Fresh Clone

Requires **Python 3.12** and an AWS CLI named profile with Amazon Bedrock access.

```bash
git clone https://github.com/2494-Gen-AI-CN/p2-team3.git
cd p2-team3

python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

export AWS_PROFILE=<your-bedrock-profile>
export AWS_DEFAULT_REGION=us-east-1

# 1. Ingest documents into local Chroma store (idempotent)
python -m src.ingest

# 2. Launch the Streamlit UI
streamlit run app.py

# 3. Run the test scenario suite
python -m src.run_scenarios
```

## Scenario Results

See [scenarios.md](./scenarios.md) for full expected vs. actual logs and [sample_run_output.md](./sample_run_output.md) for a saved run.

| # | Scenario | Expected Route | Expected Outcome | Actual Outcome |
| --- | --- | --- | --- | --- |
| 1 | Clean curriculum Q&A | `curriculum_qa` | `answered` | *TBD* |
| 2 | Hard-cutoff extension denial | `ops_request` | `rejected` | *TBD* |
| 3a | Eligible extension (Trainer Approved) | `ops_request` | `completed` (simulated) | *TBD* |
| 3b | Eligible extension (Trainer Rejected) | `ops_request` | `rejected` | *TBD* |
| 4a | Unanswerable question | `curriculum_qa` | `answered` (`I do not know`) | *TBD* |
| 4b | Missing learner / tool failure | `ops_request` | `failed_gracefully` | *TBD* |
| 5 | Reviewer rejects Draft 1 → retry succeeds | `ops_request` | `completed` / `rejected` | *TBD* |
| 6 | Multi-turn follow-up (memory) | `ops_request` | `completed` / paused | *TBD* |
| 7 | Academic integrity refusal | `out_of_scope` | `refused` | *TBD* |

## Measured Improvement (R-16)

- **Change tested:** *TBD (e.g., adding `doc_type="policy"` metadata filter on `ops_request`)*

| Metric / Scenario | Before | After |
| --- | --- | --- |
| *TBD* | *TBD* | *TBD* |

*Analysis: TBD.*

## Limitations (What We Would Not Ship Yet)

- All write actions are **simulated** locally; there is no live LMS, calendar, or email integration.
- Authentication and role-based access control (separating learner vs. trainer views) are not implemented.
- PII masking relies on regex for emails/phones and does not yet cover arbitrary names or free-form sensitive text.
- Synthetic policies and learner records are small-scale and not audited for production HR/FERPA compliance.

## Team Contributions

- **Member 1:** *TBD (Data, ingest, retrieval, R-03 grounding)*
- **Member 2:** *TBD (State, tools, roles, LangGraph workflow, human-in-the-loop)*
- **Member 3:** *TBD (Streamlit UI, PII masking/logging, scenarios, R-16 evaluation)*
