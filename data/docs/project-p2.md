---
id: CUR-P2
title: "Project 2: An AI-Assisted Business Workflow"
doc_type: curriculum
category: project_spec
week: 11
effective_date: 2026-12-16
source: https://2494-gen-ai-cn.github.io/training/projects/P2-business-workflow.html
---

# Project 2: An AI-Assisted Business Workflow

Weeks 9–11. Teams of three or four. Showcase: Week 11 Day 4 — Thu Dec 24, 2026. Hand-in: `projects/P2/` in each learner repository plus a team repository named `p2-<team name>`.

## Summary
Pick a business that is not the course's help centre and build one system for it with LangChain and LangGraph on Amazon Bedrock: a workflow that takes a request from intake to an outcome a person can check. It answers from the business's own documents, sends each request down the right route, uses tools, reviews its own draft, and stops for a person before anything consequential. The work runs from Wednesday 16 December 2026 to the showcase on Thursday 24 December 2026.

## Requirements R-01 to R-16
- R-01 Ingest into Chroma with Bedrock embeddings, idempotent. R-02 Retrieval with a reasoned k and search type, using one metadata field. R-03 Grounded structured answer with document ids; unretrieved ids flagged; "I do not know" when unsupported.
- R-04 One typed state. R-05 Four or more nodes and two or more named outcomes. R-06 Three or more routes via a conditional edge. R-07 Three distinct roles. R-08 A read tool and a simulated side-effect tool.
- R-09 Review loop with a retry counter. R-10 Human approval before the side-effect tool. R-11 A handled tool or model failure. R-12 Memory per conversation via a LangGraph checkpointer.
- R-13 Streamlit page with sources, path and approve/reject buttons. R-14 One log line per request with emails and phone numbers masked. R-15 scenarios.md written before running. R-16 One change measured before and after.

## Team rules
- Nobody commits to main directly; work arrives by pull request reviewed by a teammate, and every member has merged pull requests spread across the week.
- Python 3.12 with pinned requirements. Every model call goes to Amazon Bedrock through a named profile; no keys or account numbers are committed. Use a low-cost chat model and keep budget alerts on.

## Presentation
- Thu Dec 24, 2026, afternoon, on the call. 12 to 15 minutes per team, then questions. Every member speaks. A live run from one laptop with the README open; keep a saved scenario run in the repository as a backup.
