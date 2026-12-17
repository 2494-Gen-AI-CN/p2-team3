---
id: POL-QC
title: QC Retake Eligibility Policy
doc_type: policy
category: qc_retakes
week: general
effective_date: 2026-12-14
source: Synthetic — written by Team 3 for this project
---

# QC Retake Eligibility Policy

A QC (quality check) is the exam at the end of each technology group (qc1 to qc6). A learner who fails a QC may be scheduled for one retake under the rules below.

## Eligibility rules
- POL-QC §1 — Failed QC: a retake can only be scheduled for a QC the learner has failed. The learner record shows this as `qc_failed_count >= 1` and `last_failed_qc` naming the QC (for example QC4).
- POL-QC §2 — Mentor review first: before a retake is scheduled the learner must complete a 1:1 review session of the failed QC with a mentor (`mentor_review_done = true`). A learner's own statement that the review happened is not enough; the record must show it.
- POL-QC §3 — Retake allowance: at most 2 QC retakes per learner per cohort (`qc_retakes_used < 2`).
- POL-QC §4 — Attendance: the learner's attendance must be at least 75% (`attendance_pct >= 75`).
- POL-QC §5 — Standing: the learner's status must be `active`.

## Process
- POL-QC §6 — Approval: the desk checks the rules above, then a trainer approves or rejects the retake. In this system the scheduled retake is a simulated entry in a local log; no exam is booked anywhere.
- A learner who is not yet eligible only because of §2 should book a mentor review (see POL-MENTOR) and ask again afterwards.
