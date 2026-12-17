---
id: CUR-P0
title: "Project 0: Data Warehouse and Analytics for a Client"
doc_type: curriculum
category: project_spec
week: 5
effective_date: 2026-11-02
source: https://2494-gen-ai-cn.github.io/training/projects/P0-dataset-to-warehouse.html
---

# Project 0: Data Warehouse and Analytics for a Client

Weeks 1–5. Pairs. Showcase: Week 5 Day 5 — Fri Nov 13, 2026. Hand-in folder: `projects/P0/` in a partner's learner repository.

## Summary
Working in the same pair and with the same dataset as the data analysis mini-sprint, rebuild the dataset the way a data team would for a client: load it into a cloud warehouse, model it, and answer the client's questions from there. Two weeks, from Monday 2 November to the showcase on Friday 13 November 2026.

## Dataset
- The dataset the pair analysed in the mini-sprint: 100,000 rows or more, real, non-sensitive.
- The client is invented by the pair; the questions must be ones the data can answer.

## Build
- Ingest: a Python job driven by a configuration file (YAML, JSON or .env). It validates and cleans every record with pandas; failing rows go to a rejects table with the reason. Every run writes a load log and running the job twice adds nothing.
- Warehouse: raw files go into staging tables in the free BigQuery sandbox, then a star schema with one fact table and three or more dimension tables. One dimension is a type 2 slowly changing dimension (effective-from, effective-to, current-row flag).
- Analyse and tell: five or more BigQuery SQL files answering the client's questions, two engineered features, one correlation, three or more Matplotlib charts, and a slide deck.

## Rules
- The README opens with the business case. BigQuery credentials never come from a committed file. Transform and cleansing functions have pytest tests that do not connect to BigQuery.

## Presentation
- 15 minutes per pair, to technical and non-technical managers; queries run live in BigQuery; both partners speak.
