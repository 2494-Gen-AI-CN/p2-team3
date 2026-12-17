---
id: POL-PRIVACY
title: Learner Data & Privacy Handling
doc_type: policy
category: privacy
week: general
effective_date: 2026-12-14
source: Synthetic — written by Team 3 for this project
---

# Learner Data & Privacy Handling

- POL-PRIVACY §1 — Email addresses and phone numbers in a request are masked (as [EMAIL] and [PHONE]) before any model call or log write.
- POL-PRIVACY §2 — The learner records in this system are fictional. No real learner's name, email address, phone number or account detail is stored.
- POL-PRIVACY §3 — Learners are identified by their learner id (for example L-1001), never by contact details.
- POL-PRIVACY §4 — The workflow log keeps: when, the masked message, the route, the documents retrieved and the outcome. It stays out of Git; only a sanitized sample is committed.
