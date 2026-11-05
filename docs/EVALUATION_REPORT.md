# Evaluation Report

Generated: 2026-07-24T12:27:08.324387+00:00

This dated report was generated from the local DuckDB mart at the timestamp above; it is not live production telemetry. It never substitutes fabricated labels. Precision, recall, and F1 remain unavailable until governance-approved consensus or adjudicated authorized-ad labels exist.

## Current deterministic workflow

- **Status:** available
- **Scored Cases:** 956
- **Escalation Rate:** 1.0
- **Auto Decision Coverage:** 0.0
- **Evidence Extraction Completeness:** 0.871
- **Estimated Review Minutes Saved:** 0
- **Labeled Cases:** 0
- **Total Feedback Events:** 0
- **Precision:** None
- **Recall:** None
- **F1:** None
- **Label Note:** Precision/recall/F1 appear only after eligible authorized-ad reviewer labels exist; complaint-prior feedback is excluded.

## Rule vs. LLM comparison

The deterministic rules engine (`deterministic_rules_v1`) is the default and is evaluated for every case. An optional 5-case comparison through `src/risk/llm_evaluator.py` requires both a configured `OPENAI_API_KEY` and `ADSHIELD_LLM_ASSISTANCE_ENABLED=true`, plus an operator-triggered local POST action. Public-demo mode denies model calls. The local prototype does not authenticate that POST action; deployment-owned authorization remains required before any hosted enablement. The same contract powers the dashboard's `/api/llm-comparison` panel.

No operator-triggered model comparison was run for this report. Deterministic rule-based scoring remains the default for every case; LLM comparison is an optional, non-authoritative layer.

Sampled deterministic decisions (the authoritative default). The LLM column is intentionally empty
because no operator-triggered model comparison was run for this report — nothing is fabricated.

| Case | Source | Rule category | Severity | Rule action | LLM (optional) |
|---|---|---|---|---|---|
| cfpb-16303317 | CFPB | Financial Scam / High-Risk Financial Services | high | prioritize for analyst review | not run |
| cfpb-2866962 | CFPB | Financial Scam / High-Risk Financial Services | high | prioritize for analyst review | not run |
| cfpb-3954356 | CFPB | Financial Scam / High-Risk Financial Services | high | prioritize for analyst review | not run |
| cfpb-10134115 | CFPB | Financial Scam / High-Risk Financial Services | medium | use as risk prior | not run |
| cfpb-1251200 | CFPB | Financial Scam / High-Risk Financial Services | medium | use as risk prior | not run |

## Interpretation limits

CFPB complaints are not verified examples of policy-violating ads, and FTC rows are aggregates. These sources provide consumer-harm priors and vocabulary, not ground-truth ad enforcement labels. Human review remains required for ambiguous decisions.
