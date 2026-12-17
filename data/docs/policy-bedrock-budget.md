---
id: POL-BUDGET
title: AWS Bedrock Budget Guardrails
doc_type: policy
category: cloud_budget
week: general
effective_date: 2026-12-14
source: Synthetic — written by Team 3 for this project
---

# AWS Bedrock Budget Guardrails

## Account and access
- POL-BUDGET §1 — Every model call goes to Amazon Bedrock in a learner's own AWS account through a named AWS CLI profile. Access keys, secrets and account numbers are never committed to Git.
- POL-BUDGET §2 — Use the course's low-cost models by default: amazon.nova-lite-v1:0 for chat and amazon.titan-embed-text-v2:0 for embeddings, in us-east-1.

## Spending limits
- POL-BUDGET §3 — Keep AWS Budgets alerts switched on at USD 5 and USD 10 per month.
- POL-BUDGET §4 — If a learner's monthly Bedrock spend passes USD 20, they stop running workloads and tell a trainer the same day.
- POL-BUDGET §5 — Projects state in their README what one full scenario run costs.
- POL-BUDGET §6 — Do not run unbounded loops against a model; every agent loop needs a fixed retry or step limit.
