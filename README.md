# AdShield AI — a governed risk-review system for commercial ads

**One risky ad should be explainable in a single screen, and one policy change should never ship without evidence.** AdShield AI is a working, bilingual (English / 中文) **governed workflow prototype for commercial ads risk review**: real public harm data in, versioned detection strategies, an explainable review queue, human decisions, and a promotion gate that refuses to enforce what the evidence cannot support.

### Public demo status — unavailable

The configured public URL is [adshield-ai-seven.vercel.app](https://adshield-ai-seven.vercel.app/), but the root and API currently return **HTTP 402 `DEPLOYMENT_DISABLED`** (verified 2026-08-31). Vercel reports the mapped artifact as built, so this is an account/team deployment restriction rather than proof that the application is healthy. Until the restriction is cleared and the root plus readiness API are re-verified, use the local interview demo and do not present this link as live.

**A five-minute role-specific walkthrough** ([full interview script](docs/INTERVIEW_WALKTHROUGH.md)):

1. **Command Center.** Establish source scope, freshness, authorized-versus-proxy evidence, human authority, and the production **HOLD** before discussing scores.
2. **Review Queue.** Open one existing CFPB-derived case and explain why its deterministic triage signal deserves analyst attention. The badge states whether the text is a public consumer narrative or a generated structured complaint summary.
3. **Investigation Desk.** Move progressively through Source Evidence → Deterministic Signals → Policy Reference → Optional Model Assistance → Reviewer Decision → Audit Trace. Source records, derived signals, model suggestions, and human decisions never share the same authority; the existence of a complaint record does not verify its allegations.
4. **Launch Readiness.** Close on **HOLD**: no authorized platform ads, governance-approved enforcement labels, organization-verified reviewer identity, mature monitoring history, or policy-owner approval. Passing an offline benchmark is not authority to enforce.

**Why this problem matters:** ads risk teams are judged on decisions they must defend — to advertisers, regulators, and their own reviewers. The hard part is rarely the classifier; it is keeping decision authority, evidence, and iteration safety intact while operating at volume under incomplete information. This project is about that layer.

**Built independently.** The current tracked mart contains 956 CFPB-derived cases: **249 with public consumer narratives** and **707 represented by generated structured product/issue summaries**. Those counts are computed from the database at runtime. The demo also includes official FTC Consumer Sentinel 2024 aggregates and an aggregate descriptive comparison using 500 real web ads and 1,025 independent annotators (UW CHI 2021), alongside curated development and held-out scenario manifests, automated tests, CI, and an external reachability monitor. No model is trained on these sources; they supply vocabulary, descriptive source-context priors, workflow examples, and external participant-perception context for a deterministic rule engine. Precision, recall, and F1 remain withheld until governance-approved consensus or adjudicated authorized-ad labels exist.

AdShield AI is **not** a production TikTok enforcement system, a legal conclusion engine, an autonomous agent, or evidence of model accuracy. It is a governed case-review prototype showing what evidence exists, what may be derived from it, what an optional model may suggest, and what only an authorized human may decide.

**Target users:** risk strategy analysts, policy operations analysts, and bilingual (EN/ZH) ad reviewers.

[Product architecture](docs/PRODUCT_ARCHITECTURE.md) · [Strategy lifecycle](docs/STRATEGY_LIFECYCLE.md) · [Decision trace](docs/DECISION_TRACE.md) · [Truth boundaries](docs/DATA_SCOPE_AND_TRUTH_BOUNDARIES.md)

The full operating loop the product demonstrates:

**discover risk → define taxonomy and signals → configure policy → shadow a strategy → detect cases → route decisions → review evidence → diagnose metrics → evaluate tradeoffs → iterate safely**

[![CI](https://github.com/bobaoxu2001/adshield-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/bobaoxu2001/adshield-ai/actions/workflows/ci.yml) [![Production evidence monitor](https://github.com/bobaoxu2001/adshield-ai/actions/workflows/production-smoke.yml/badge.svg)](https://github.com/bobaoxu2001/adshield-ai/actions/workflows/production-smoke.yml)

Historical screenshots are retained under `docs/screenshots/`, but are not presented here as current-state proof. The latest build must be verified against the live local data contract because provenance counts and readiness state can change after a mart rebuild.

## What makes it credible

- **Policy configuration is structured and inspectable.** Hierarchical taxonomy, reusable signals, positive exceptions, policy packs, and ownership metadata are persisted as a candidate governance overlay; the existing deterministic engine remains authoritative.
- **Promotion and rollback fail closed.** The current strategy is authoritative; candidate v2.1 stays in shadow. A tested RBAC state machine requires benchmark quality, authorized ads, independent labels, reviewer identity, SLA compliance, policy approval, a release-manager action, and an auditable reason before promotion; rollback restores the prior version without rewriting history.
- **Every decision is traceable.** The Investigation Desk exposes source scope, normalized text, negative and positive signals, unavailable modalities, score and confidence components, policy references, strategy version, routing, optional LLM status, and reviewer feedback.
- **Evaluation scopes never mix.** Real public records, authorized ads, 60 curated benchmark scenarios, hypothetical business assumptions, and test fixtures are isolated.
- **Operational tradeoffs are visible.** Threshold sensitivity, reviewer capacity, routing volume, missed-risk exposure, false-positive scenarios, stage latency, throughput, and illustrative cost/revenue guardrails are displayed with their limitations.
- **Failed gates produce an operating plan.** Benchmark gaps are attributed to taxonomy, routing, evidence, or exception handling with an accountable owner and next test; capacity passing never overrides a quality hold.
- **Metric diagnosis ends in an analyst action.** A plain-language readout identifies whether descriptive movement is driven more by sample mix or within-segment rate before any threshold change is considered.
- **Bounded Mandarin and modality adapters are demonstrated by automated tests.** Coverage includes literal terms, normalized pinyin, character splitting, four explicit homophone substitutions, off-platform signals, and provenance-tagged caller-supplied OCR/ASR text. The adapter does not authenticate an upstream service. Novel code words and raw-media understanding remain human-review boundaries.
- **Reviewer operations have explicit controls and an explicit identity limit.** The domain contract requires two different declared reviewer IDs for consensus, sends disagreement to adjudication, and admits only consensus or adjudicated authorized-ad labels to evaluation. Self-declared local headers demonstrate the state machine but cannot prove two people and are not production authentication.
- **Public evidence is used at its real evidentiary level.** A pinned UW research source contributes aggregate evidence from 500 real web ads, 1,025 independent annotators, and 5,104 ratings. It supplies external participant-perception context under an analyst-authored category mapping without being mislabeled as TikTok enforcement truth. A separate TikTok Commercial Content API raw-page connector is approval-gated and is not yet normalized into the product mart.

## Product surfaces

| Surface | Operating decision |
|---|---|
| Command Center | What evidence is loaded, and what is explicitly excluded from real-data KPIs? |
| Emerging Risks | Which recent evidence terms, n-grams, and source/category mix changes merit investigation? |
| Review Queue + Investigation Desk | Why was this case prioritized, under which strategy, and what must a human decide? |
| Advertiser Integrity | What content-, campaign-, or advertiser-level evidence is actually available? |
| Policy Studio | Which taxonomy, signals, exceptions, and policy packs are active and versioned? |
| Strategy Builder | How would a candidate configuration route work in shadow mode? |
| Strategy Evaluation | How do thresholds affect review load, missed-risk scenarios, and illustrative business guardrails? |
| Metric Diagnosis | Is a change driven by sample composition or within-segment rate, and is the system healthy? |
| Benchmark Lab | How does deterministic behavior compare with 60 curated labels? |
| Human Feedback | Which quality metrics are eligible only after valid reviewer labels exist? |
| Public Evidence | Which real public sources are loaded, what do their labels mean, and which production gates can they never satisfy? |
| Launch Readiness | Which benchmark, data, labeling, identity, SLA, approval, and rollback gates pass—or correctly block production? |
| System & Data | What can each data scope support—and what can it never support? |

## Truth boundaries

AdShield AI has no access to private platform systems, proprietary enforcement decisions, advertiser history, or internal labels. It now includes a strict authorized-batch validation contract, but the public snapshot still contains none of those records.

- CFPB complaints are not advertisements, verified violations, or ad-level enforcement ground truth. The UI distinguishes source-provided **public consumer narratives** from generated **structured complaint summaries** built from product/issue fields. Both can only support descriptive risk priors, workflow examples, and analyst research routing—never ad approve/reject actions.
- FTC data is aggregate reported consumer-harm evidence, not ad-level labels.
- Meta Ad Library creative ingestion is optional and only runs with an authorized token. The public snapshot currently contains no Meta creatives and shows an explicit empty state.
- The UW Ad Perceptions source contributes aggregate participant-perception evidence from real web ads. Its category mapping is analyst-authored, it is not an enforcement-label source, and it cannot unlock production quality gates.
- TikTok Commercial Content API raw-page retrieval is implemented against the official API, but normalization and product-mart loading are not. The product therefore remains an explicit zero-TikTok-record state even if approved `research.adlib.basic` access is configured.
- Curated benchmark scenarios are hypothetical and never enter real-public dashboard KPIs.
- Precision, recall, F1, accuracy, false-positive rate, and false-negative rate remain unavailable without governance-approved consensus or adjudicated authorized-ad labels. One ordinary or self-declared review is insufficient.
- All financial and capacity values are labeled **“Illustrative scenario assumptions, not observed business values.”**
- LLM evaluation is optional, server-disabled by default, non-authoritative, strictly bounded, and empty unless explicit server enablement, a configured provider key, and an operator-triggered local call are all present. It is disabled in the public demo even if a key exists.

See [Data Scope and Truth Boundaries](docs/DATA_SCOPE_AND_TRUTH_BOUNDARIES.md).

## Interview Architecture

```text
Public / Proxy Evidence
        ↓
Deterministic Triage
        ↓
Case Investigation
        ↓
Policy Retrieval
        ↓
Optional LLM Assistance
        ↓
Human Review
        ↓
Governance Gate
        ↓
Evaluation / Promotion
```

The LLM is not the final decision-maker. Unknown or unmapped cases prefer an explicit no-match state and human policy review over a fabricated category-specific reference.

## System architecture

```text
FTC archive + CFPB API/mirror + optional authorized Meta API
                         │
              manifests + normalized Parquet
                         │
                         ▼
       taxonomy → signals → exceptions → policy packs
                         │
                         ▼
          current strategy + candidate shadow strategy
                         │
                         ▼
 evidence extraction → scoring → source guardrail → routing
                         │
                         ▼
 DuckDB decision/benchmark marts → FastAPI → React workspace
                         │
                         ▼
 attributed feedback → independent labels → SLA monitor → controlled promotion / rollback
```

The configured deployment is designed to use a tracked, read-only DuckDB snapshot; its current HTTP 402 state is documented above and is not treated as a live demo. Local runs persist attributed reviewer feedback separately from original decisions. The production-control domain service is implemented and tested; a real deployment still needs a governed identity provider, durable store, authorized data, and restored public reachability. See [Product Architecture](docs/PRODUCT_ARCHITECTURE.md), [Strategy Lifecycle](docs/STRATEGY_LIFECYCLE.md), and [Production Governance](docs/PRODUCTION_GOVERNANCE.md).

## Real public data

| Source | Permitted use | Current demo |
|---|---|---|
| [FTC Consumer Sentinel 2024](https://www.ftc.gov/reports/consumer-sentinel-network-data-book-2024) | Aggregate category and harm priors | Loaded |
| [CFPB Consumer Complaint Database](https://www.consumerfinance.gov/data-research/consumer-complaints/) | Descriptive risk priors, workflow examples, taxonomy input, research prioritization | Current snapshot: 956 derived cases = 249 public narratives + 707 structured summaries; runtime counts come from the mart |
| [UW CHI 2021 Ad Perceptions](https://badads.cs.washington.edu/datasets.html) | Descriptive aggregate participant-perception context under an analyst-authored category mapping | 500 ads / 1,025 annotators / 5,104 ratings loaded |
| [Meta Ad Library API](https://www.facebook.com/ads/library/api/) | Authorized public ad creatives | Optional; explicit empty state without token |
| [TikTok Commercial Content API](https://developers.tiktok.com/products/commercial-content-api/) | Approved public ad and advertiser metadata | Approval-gated raw connector; no normalization/product-mart path; 0 product records |
| Public ad-policy guidance (Google Ads, Meta Advertising Standards, TikTok, FTC) | Short source-linked policy summaries, mapped per risk category | 25 rules across four source families; publisher coverage varies by category |

Raw retrievals are timestamped locally; normalized data and the writable mart are reproducible and Git-ignored. The deployment snapshot contains only the public fields required by the read-only product.

## Run and verify

Prerequisites: Python 3.11+, Node 20+, `uv`, and `npm`.

```bash
make install
make ingest
make transform
make test
make dev
```

Open `http://127.0.0.1:5173`. The deterministic interview demo does not require a model key. Optional credentials belong only in a Git-ignored `.env`:

- `META_ACCESS_TOKEN` enables authorized Meta Ad Library ingestion.
- `TIKTOK_RESEARCH_ACCESS_TOKEN` enables approval-gated raw retrieval only; it does not automatically normalize records into the product mart.
- `OPENAI_API_KEY` supplies a provider credential, but does not enable model calls by itself.
- `ADSHIELD_LLM_ASSISTANCE_ENABLED=true` may enable the bounded, non-binding comparison only in a local environment controlled by the operator; public-demo mode still denies it.

No credential is required for the deterministic public-data demo.

## Data model

Core tables include:

- Evidence: `ftc_fraud_categories`, `cfpb_complaints`, `ads`, `ad_risk_scores`, `policy_rules`
- Governance: `risk_taxonomy_versions`, `risk_signals`, `risk_exceptions`, `policy_packs`
- Lifecycle: `strategy_versions`, `strategy_assignments`, `strategy_shadow_results`, `decision_trace`
- Evaluation: `curated_benchmark_cases`, `benchmark_results`, `emerging_risk_candidates`
- Human loop: `human_review_feedback`, `reviewer_identity_audit`, independent assignments/labels/adjudication adapter contract

## Evaluation

The repository contains 60 isolated curated scenarios: 15 English, 15 Mandarin, 10 evasion/mixed-language, 10 positive-exception, and 10 advertiser-behavior cases. Reported benchmark values are agreement or coverage against those curated labels—not production quality metrics. Threshold sensitivity is calculated across the same isolated scope.

The frozen v1 benchmark is 50% category, 66.7% routing, and 30% exception routing. Shadow v2.1, evaluated against the same labels, reaches 93.3%, 100%, and 100%.

**These 60 scenarios are a development set, not a test set.** Candidate v2.1's category-precedence and routing rules were written while remediating these specific failures, so its agreement is *regression coverage over known defects* — not evidence that it generalizes to unseen ads. A second, same-author manifest was held out from that tuning pass; its scenario count is read dynamically from `/api/holdout-benchmark`. The current snapshot shows v2.1 dropping from 93.3% / 100% development agreement to **50.0% / 72.2%** held-out category / routing agreement. That demonstrates limited transfer across these authored surface forms, not production or externally validated generalization. Both held-out measures are hard promotion gates, so this known quality gap cannot be bypassed even if other controls are later supplied. Launch Readiness remains **HOLD** for that gap and because the project still lacks authorized platform enforcement truth, organization-verified identity, reviewer SLA history, mature availability history, and policy approval.

The [UW ad-perception dataset](docs/EXTERNAL_VALIDATION_UW.md) is used at its real evidentiary level: the ads are image screenshots with no text, so the engine cannot score them. Aggregate participant perceptions are compared with two AdShield categories through an analyst-authored mapping. The result is descriptive category-level alignment, not validation of a taxonomy ranking or per-ad agreement.

Rule-vs-LLM comparison reports category, evidence, routing, unsupported-evidence heuristic, latency, failure, and cost availability. Without an operator-triggered call under the server-side controls, every LLM metric remains empty rather than fabricated.

See [Benchmark Methodology](docs/BENCHMARK_METHODOLOGY.md) and [Strategy Evaluation](docs/STRATEGY_EVALUATION.md).

## Documentation

- [Five-minute interview walkthrough](docs/INTERVIEW_WALKTHROUGH.md)
- [Product Architecture](docs/PRODUCT_ARCHITECTURE.md)
- [Risk Taxonomy](docs/RISK_TAXONOMY.md)
- [Policy Studio](docs/POLICY_STUDIO.md)
- [Strategy Lifecycle](docs/STRATEGY_LIFECYCLE.md)
- [Decision Trace](docs/DECISION_TRACE.md)
- [Advertiser Integrity](docs/ADVERTISER_INTEGRITY.md)
- [Risk Scoring Methodology](docs/RISK_SCORING_METHODOLOGY.md)
- [Benchmark Methodology](docs/BENCHMARK_METHODOLOGY.md) — tuned development set vs same-author held-out check
- [Strategy Evaluation](docs/STRATEGY_EVALUATION.md)
- [Metric Dictionary](docs/METRIC_DICTIONARY.md)
- [Data Scope and Truth Boundaries](docs/DATA_SCOPE_AND_TRUTH_BOUNDARIES.md)
- [External Evidence (UW ad perceptions)](docs/EXTERNAL_VALIDATION_UW.md)
- [Public Evidence Register](docs/PUBLIC_EVIDENCE_REGISTER.md)
- [Real Ads Enrichment (Meta connector)](docs/REAL_ADS_ENRICHMENT.md)
- [Production Governance](docs/PRODUCTION_GOVERNANCE.md)

## Responsible use

This is a decision-support prototype, not a legal conclusion or autonomous enforcement service. Risk scores prioritize review and are not calibrated probabilities. Public complaint volume is not market-share adjusted and cannot establish prevalence or company misconduct. High-severity exceptions never silently clear risk; ambiguous, market-specific, and source-limited cases remain human decisions.
