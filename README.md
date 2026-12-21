# 2494 Cohort Operations Desk (`p2-team3`)

An AI-assisted business workflow built with **LangChain**, **LangGraph**, **Chroma**, **Streamlit** and **Amazon Bedrock** for Project 2 of the 2494 Gen-AI Python training program.

## Business & Users

- **Business:** the 2494 Cohort Operations Desk. It answers curriculum and schedule questions, and it handles learners' operational requests (lab/project extensions, QC retakes, excused absences) under written cohort policies.
- **Users:** **Learners**, who ask questions or make requests, and **Trainers**, who approve or reject every consequential action on the Streamlit page before it runs.
- **What it must never do:** answer from outside its documents or invent a citation (it says "I do not know."); write graded project, lab or QC work; change a learner's record without a trainer's approval; send an email address or phone number to a model or a log; claim that a simulated action happened in the real world.

> Full design and implementation plan: [PLAN.md](./PLAN.md) · Test scenarios: [scenarios.md](./scenarios.md)

## Workflow Graph

```mermaid
flowchart TD
    START([START]) --> N1["mask_and_triage<br/>PII mask + Intake Triage role + code guards"]
    N1 -->|curriculum_qa| N2["curriculum_qa<br/>grounded RAG + citation check"]
    N1 -->|ops_request| N3["ops_worker<br/>Cohort Ops Coordinator role + read tools"]
    N1 -->|trainer_escalation| N7["escalate_to_trainer"]
    N1 -->|"out_of_scope / missing id"| N8["fixed_reply"]
    N1 -->|model error| N9["handle_failure"]

    N2 -->|error| N9
    N3 -->|"tool or model error"| N9
    N3 --> N4["policy_reviewer<br/>Program Policy Reviewer role + code clause checks"]

    N4 -->|"rejected, retry_count ≤ 2"| N3
    N4 -->|"rejected, retry_count > 2"| N7
    N4 -->|"approved, nothing to execute"| N10
    N4 -->|"approved, eligible action"| N5["human_approval_gate<br/>LangGraph interrupt()"]

    N5 -->|Approve| N6["execute_simulated_action<br/>simulated write tool"]
    N5 -->|Reject| N10
    N6 -->|tool error| N9
    N6 --> N10

    N2 --> N10["finalize<br/>memory + one log line"]
    N7 --> N10
    N8 --> N10
    N9 --> N10
    N10 --> END([END])
```

**Named outcomes:** `answered` · `completed` · `rejected` · `sent_to_person` · `refused` · `needs_info` · `failed_gracefully`.

| Node | Its one job |
| --- | --- |
| `mask_and_triage` | Masks PII, asks the **Intake Triage** role for a route and ids, then applies the code's guards (integrity regex, id validation, memory fallback, missing-id check). |
| `curriculum_qa` | Retrieves 4 chunks and answers with the R-03 `GroundedAnswer` chain; code drops any cited id that was never retrieved. |
| `ops_worker` | **Cohort Ops Coordinator**: reads the learner and checkpoint records with the read tools, retrieves policy chunks, drafts an `OpsDraft`. |
| `policy_reviewer` | **Program Policy Reviewer**: a model checklist on the wording, plus `src/rules.py` re-checking every numeric clause from the raw records. |
| `human_approval_gate` | Pauses with `interrupt()` and shows the trainer the exact action; only an explicit "approve" continues. |
| `execute_simulated_action` | Runs the side-effect tool, which appends a `[SIMULATED]` line to `logs/simulated_actions.jsonl`. |
| `escalate_to_trainer` | Hands the request to a person (simulated queue entry). |
| `fixed_reply` | Fixed text for refusals and for missing ids; no model call. |
| `handle_failure` | Turns a tool or model error into a readable message. |
| `finalize` | Adds the reply to the conversation memory and writes the request's one log line. |

### What the model decides and what our code decides

| The model proposes | Our code decides (file) |
| --- | --- |
| A route and the learner/checkpoint ids | The route must be one of 4 (`Literal` schema); ids typed in the message override the model's; checkpoint ids must be known; academic-integrity requests are refused by regex; missing ids are filled from the conversation or asked for (`src/graph.py`) |
| Which docs it cited | Any cited id not retrieved is flagged and dropped; no verified source → "I do not know." (`src/retrieval.py`) |
| An eligible/ineligible draft | Every numeric clause is recomputed from the raw records; a contradicting decision, a missing governing policy, an unretrieved citation or a "has been granted" claim is rejected (`src/rules.py`) |
| — | The retry cap (2), the action payload (built from validated fields, not model text), and whether anything runs at all (only an explicit trainer "approve") (`src/graph.py`) |

## Data Sources

All data is committed and small (30 docs, 95 chunks, a 20 KB SQLite file), plus the mirrored notes site (5.7 MB; 48 daily pages, 2,207 chunks) and its saved embeddings (4 MB).

- **Curriculum docs (`data/docs/week-*.md`, `project-*.md`, `mini-sprint.md`, `exit-criteria.md`, `interview-practice.md`, `course-links.md`; 18 docs, `doc_type: curriculum`):** written by us from the public pages of `https://2494-gen-ai-cn.github.io/training/` (schedule, project specs, exit criteria, interview guide, course links such as RevOps for timesheets). Each doc keeps its source URL.
- **Cohort policy docs (`data/docs/policy-*.md`; 12 docs, `doc_type: policy`):** synthetic, written by Team 3. They cover extensions, QC retakes, attendance and excused absences, mentoring, Bedrock budget, academic integrity, team Git rules, graduation, escalation, accommodations, privacy, and the checkpoint calendar. Clauses are numbered (e.g. `POL-EXT §3`) so drafts and reviews can cite them.
- **Records (`data/cohort.db`, rebuilt by `python data/build_db.py`):** 12 fictional learners and 9 checkpoints. No real person's name, email address, phone number or account detail is stored anywhere in this repository.

Every doc has front matter with `id`, `title`, `doc_type`, `category`, `week` and `effective_date`.

## Ingest & Retrieval (R-01, R-02)

- **Ingest (`src/ingest.py`):** splits each doc at its `##` headings, then at 900 characters (120 overlap) when a section is long. The title and section travel inside each chunk. Chunks are embedded with Titan v2 and upserted into the Chroma collection `cohort_ops_docs` with ids `<doc_id>::chunk-<n>`. A second run embeds nothing: unchanged chunks are skipped by content hash, changed ones are upserted, and deleted ones are removed.
- **Daily notes (`src/notes_chunks.py`):** the 48 daily pages in `notes/site` go into a second collection, `course_notes`. Each lesson is split at its h2/h3 headings, then at 1,500 characters between paragraphs, and code stays with the paragraph before it. Quizzes, practice tasks, their answers and source lists are left out.
- **Saved embeddings (`data/notes_vectors.npz`):** Bedrock allows our account about one embedding call a second, so embedding the notes takes about 40 minutes. The vectors are committed, and ingest reuses every one whose text is unchanged. After refreshing the notes, run `python -m src.ingest --save-vectors`.
- **Why two collections:** the notes are about 24 times larger than our own documents and would crowd them out of a shared top 4. Questions about how something works get 4 chunks from our documents and 3 from the notes. Schedule, date, policy and link questions use our documents only. Extension, retake and absence requests never search the notes.
- **Retriever (`src/retrieval.py`):** MMR, `k=4` out of `fetch_k=12`. The weekly docs share a lot of vocabulary, so plain similarity search tends to return near-duplicate chunks; MMR keeps the best match and then prefers chunks that add something new. Four chunks cover a whole policy's clauses plus one neighbour while keeping each Nova Lite call cheap.
- **Metadata use:** `doc_type="policy"` filters retrieval on the ops route, and `doc_id · doc_type · week` is shown beside every answer on the page. Sources with a public page (the curriculum docs) link to it; the synthetic policies have none, so they stay plain text.

## Notes Page

The **Notes** page is a mirror of the public notes site, `https://2494-gen-ai-cn.github.io/training/`, stored in `notes/site`. Run `python data/fetch_notes.py` to refresh it. Highlight text, type a question, and the answer appears in the sidebar.

The open page is tried first, and the model must quote the sentence it relied on; code checks that the sentence is really there. If the page does not cover the question, the other daily notes are searched, with the same citation check as the desk, and the sidebar says so. Anything else gets "I do not know". These questions do not go through the graph, but they get the same PII masking and request log (`route: notes_qa`).

## Models, Region & Cost

- **AWS Region:** `us-east-1`
- **Chat model:** `amazon.nova-lite-v1:0` (on-demand, temperature 0)
- **Embedding model:** `amazon.titan-embed-text-v2:0`
- **One full scenario run (10 scenarios, 11 requests):** ~41.8 K input + ~3.2 K output Nova Lite tokens = **≈ USD 0.0033**, measured by `src/run_scenarios.py` with LangChain's usage callback. Query embeddings add under USD 0.0001.
- **One-time ingest:** ~8 K Titan tokens ≈ USD 0.0002.
- Prices used: Nova Lite USD 0.00006 / 1 K input and 0.00024 / 1 K output tokens; Titan v2 USD 0.00002 / 1 K tokens (on-demand, us-east-1).

## Setup & Running from a Fresh Clone

Requires **Python 3.12** and an AWS CLI **named profile** whose IAM user or role may call `bedrock:InvokeModel` on `amazon.nova-lite-v1:0` and `amazon.titan-embed-text-v2:0` in `us-east-1`. No keys go in the repository.

```bash
git clone https://github.com/2494-Gen-AI-CN/p2-team3.git
cd p2-team3

python3.12 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

export AWS_PROFILE=<your-bedrock-profile>
export AWS_DEFAULT_REGION=us-east-1

# 0. Offline tests (no Bedrock calls)
python -m pytest -q

# 1. Ingest the documents into ./chroma_db (safe to re-run)
python -m src.ingest

# 2. Run every scenario and save the transcript
python -m src.run_scenarios --label final --save-sample

# 3. Launch the page
streamlit run app.py
```

`data/cohort.db` is committed. `python data/build_db.py` rebuilds it from the records in that script.
Runtime files go to `chroma_db/` and `logs/` (`workflow.jsonl`, `simulated_actions.jsonl`, `escalations.jsonl`, `checkpoints.sqlite`), and both folders are git-ignored.

**Switches:** `CITE_ALLOWLIST=0` and `HOME_SEARCH_NOTES=0` reproduce the two R-16 "before" runs; `OPS_POLICY_FILTER=0` turns off the policy filter; `COHORT_DB_PATH=/nope` simulates a database outage (→ `failed_gracefully`).

## Scenario Results

Expected values were written in [scenarios.md](./scenarios.md) before running. The recorded run is in [sample_run_output.md](./sample_run_output.md) and [`results/final.json`](./results/final.json), with log lines in [sample_log.jsonl](./sample_log.jsonl).

| # | Scenario | Expected route → outcome | Actual route → outcome | Pass |
| --- | --- | --- | --- | --- |
| 1 | Clean curriculum Q&A | `curriculum_qa` → `answered` | `curriculum_qa` → `answered` (cites `CUR-W10`) | ✅ |
| 2 | Hard-cutoff extension denial | `ops_request` → `rejected` | `ops_request` → `rejected` (POL-EXT §1, §6) | ✅ |
| 3a | Eligible extension, trainer approves | `ops_request` → `completed` | paused → Approve → `completed`, 1 `[SIMULATED]` entry | ✅ |
| 3b | Eligible extension, trainer rejects | `ops_request` → `rejected` | paused → Reject → `rejected`, nothing written | ✅ |
| 4a | Unanswerable question | `curriculum_qa` → "I do not know" | `curriculum_qa` → `answered`: "I do not know." | ✅ |
| 4b | Tool failure (unknown learner) | `ops_request` → `failed_gracefully` | `ops_request` → `failed_gracefully` | ✅ |
| 5 | Reviewer rejects draft 1, retry succeeds | `ops_request` → `rejected`, 2 drafts | draft 1 rejected (POL-EXT §6), draft 2 approved → `rejected` | ✅ |
| 6 | Follow-up using memory | turn 2 pauses → `completed` | L-1004 / W10-LAB recalled → Approve → `completed` | ✅ |
| 7 | Academic-integrity refusal | `out_of_scope` → `refused` | `out_of_scope` → `refused` | ✅ |
| 8 | Accommodation → a person | `trainer_escalation` → `sent_to_person` | `trainer_escalation` → `sent_to_person` | ✅ |

## Measured Improvements (R-16)

### 1. Naming the only ids the model may cite

**What we saw first:** on the baseline, scenario 1 sometimes cited `CUR-W16`, a document that does not exist (the course has 11 weeks). The R-03 check flagged it and kept it out of the sources, but the run still failed that scenario's "no unverified citation" check.

**The one change:** one sentence added to the grounded-answer prompt that lists the retrieved doc ids as the only ids it may cite (`src/retrieval.py`, switch `CITE_ALLOWLIST`). Nothing else changed. We ran the same 10 scenarios 5 times with the change off and 5 times with it on (temperature 0, same data and code otherwise); the runs are in `results/r16-before-*.json` and `results/r16-after-*.json`.

| Metric (5 runs × 10 scenarios each) | Before (`CITE_ALLOWLIST=0`) | After (`CITE_ALLOWLIST=1`) |
| --- | --- | --- |
| Scenarios passed | 48 / 50 | **50 / 50** |
| Scenario 1 passed | 3 / 5 runs | **5 / 5 runs** |
| Citations to ids never retrieved | 2 (`CUR-W16` ×2) | **0** |
| Chat tokens per full run | ~45,030 | ~45,060 (+0.1 %) |
| Chat cost per full run | USD 0.0033 | USD 0.0033 |
| Drafts reviewed per run | 6.0 | 6.0 |

**Why it helped:** the bad id was not a retrieval miss. `CUR-W10` was retrieved and cited correctly; the model also added an id that matched the `CUR-W..` pattern. Giving it the exact list of allowed ids removed the guess, and it cost about 30 extra input tokens per full run. The check in code is still there: if the model ignores the list, the id is flagged rather than trusted. Five runs per side is a small sample, so we read this as "the failure went from 2 in 5 runs to 0 in 5", not as a rate.

**A change that did not help (measured separately):** we also compared ops-route retrieval with and without the `doc_type="policy"` filter (`OPS_POLICY_FILTER=0`, `results/ablation-*.json`, one run each). Without the filter, 19 / 20 retrieved ops chunks were policy chunks; with it, 20 / 20. The governing policy was retrieved in 5 / 5 cases both ways, and every outcome was identical. The ops query already says "<type> policy eligibility rules", so the filter is a safety net rather than a fix. We kept it.

### 2. Letting the desk search the daily notes

**What we saw first:** the desk knew which week covered a topic but not the topic itself. It said "I do not know" to most lesson questions, and some answers were confidently wrong. It said a LangGraph node "continues from the point of interruption" after `interrupt`, but the notes say the node runs again from its first line.

**The one change:** for questions about how something works, the desk also searches the 48 daily notes (3 chunks, from their own collection). Both sides ran the same code with only `HOME_SEARCH_NOTES` different. `src/eval_notes.py` holds the questions: 13 that need the notes, and 12 that must not change (dates, policies, links, and things the desk should decline).

| Metric (5 runs per side) | Before (`HOME_SEARCH_NOTES=0`) | After (`HOME_SEARCH_NOTES=1`) |
| --- | --- | --- |
| Lesson answers with the expected facts | 20 / 65 | **56 / 65** |
| Lesson answers citing the expected notes page | 0 / 65 | **54 / 65** |
| Questions that must not change | 60 / 60 | 60 / 60 |
| Scenarios passed | 50 / 50 | 50 / 50 |
| Citations to ids never retrieved | 0 | 0 |
| Chat tokens per scenario run | ~45,850 | ~46,920 (+2.3 %) |
| Chat cost per scenario run | USD 0.0033 | USD 0.0034 |

**The first version made two things worse.** It searched the notes for every general question. "What is the refund policy?" then returned the policy of a made-up shop from the lessons, in 5 of 5 runs, although the prompt said not to. Scenario 1 also cited a notes page instead of our weekly schedule, and failed. Now a small model call labels each general question "lesson" or "program", and code searches the notes only for lessons. Adding that label to the triage role instead made triage fail, so it is a separate call.

**What still fails:** "What does git revert do?" gets "I do not know" every time. "What is the difference between precision and recall?" passes 1 run in 5, because the answer quotes one lesson's image example instead of a general definition.

**How far to trust this:** we wrote the questions ourselves, and the checks look for key facts rather than grade the whole answer. After a first look we loosened one check that had rejected a correct answer. We added 7 questions after finding the refund problem, to test the fix on cases it was not written for. The table is from a full re-run after all of that.

## Limitations (What We Would Not Ship Yet)

- On the Notes page, code checks that the sentence behind an answer is on the page, not that it answers the question. In testing, one question about another topic got a true but off-topic answer.
- Every write is **simulated**: one line in a local JSONL file. There is no LMS, calendar or email integration, and a simulated approval does not update `extensions_used`, so the same extension could be approved twice.
- There is no authentication and no separate learner and trainer views. Anyone on the page can press Approve.
- PII masking covers only email addresses and phone numbers, by regex. Names, addresses and free-text health details are not masked.
- Nova Lite's review is only trusted for wording. Correctness rests on the code checks in `src/rules.py`, which mirror the policy numbers by hand, so changing a policy doc means changing `src/config.py` too.
- A request that pauses and is never answered writes no log line (the line is written when the request finishes).
- The records and policies are small and synthetic, and they have not been checked for real HR, privacy or accessibility compliance.
- Grounded answers can be correct but incomplete (scenario 1 lists Week 10's Mon–Thu topics and skips Friday's LangGraph day). There is no answer-quality evaluation beyond citations.

## Repository Layout

```text
app.py                    Streamlit entry point: Home and Notes in the top right (R-13)
views/home.py             Home: the Cohort Operations Desk
views/notes.py            Notes: the course notes, with questions about highlighted text
notes/                    the notes frame (index.html) and the mirrored site (site/)
assets/loading.svg        animated logo shown while a request runs
src/config.py             model ids, paths, limits, policy numbers
src/ingest.py             R-01 idempotent ingest
src/retrieval.py          R-02 retriever, R-03 grounded answer + citation check
src/state.py              R-04 typed state and role schemas
src/roles.py              R-07 the three roles' prompts
src/tools.py              R-08 read tools + simulated write tool, R-11 ToolError
src/rules.py              R-09 code clause checks used by the reviewer
src/graph.py              R-05/06/09/10/11/12 nodes, edges, interrupt, checkpointer
src/notes.py              answers a question about a highlight: its page first, then the other notes
src/notes_chunks.py       splits the daily notes for the course_notes collection
src/eval_notes.py         lesson and guard questions, before and after the notes were added
src/notes_frame.py        declares the notes frame as a Streamlit component
src/loader.py             the loading animation
src/pii.py                R-14 masking + JSONL log
src/scenarios.py          R-15 scenario definitions
src/run_scenarios.py      R-15/R-16 runner, cost tracking
tests/test_guards.py      41 offline tests
data/docs/, data/cohort.db, data/build_db.py, data/fetch_notes.py
scenarios.md, sample_run_output.md, sample_log.jsonl, results/
```

## Team Members

Tristan Nguyen, Shashwat Sharma
