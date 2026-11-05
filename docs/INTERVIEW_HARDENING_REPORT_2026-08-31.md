# AdShield AI interview hardening report — 2026-08-31

## A. Verdict

**HOLD.**

- **Local secondary interview demo:** verified usable for a 3–5 minute technical deep dive at `http://127.0.0.1:5173`.
- **Public/live and overall verdict:** HOLD because both the configured public root and `/api/health` still return HTTP 402 `DEPLOYMENT_DISABLED`.
- **Production decision:** HOLD with eight explicit product-gate blockers. The application does not convert local demo readiness into a production-readiness claim.

## B. Exact issues fixed

| Issue | Verified fix |
|---|---|
| Existing worktree changes could be overwritten | Recorded the pre-change baseline, preserved the existing 16 modified tracked files and earlier untracked hardening artifacts, and made no reset or destructive checkout. |
| 956 CFPB records were described too uniformly | Preserved mutually exclusive `public_narrative` and `structured_summary` fields plus `has_public_narrative`, `text_kind`, source label, and provenance through normalization, DuckDB, repository, API, queue, and case detail. Runtime counts are 956 derived cases = 249 public narratives + 707 structured summaries. |
| Complaint allegations could be mistaken for facts | Investigation Desk now says `SOURCE RECORD`; it explicitly states that record existence/provenance is observed while allegations and claims inside the record remain unverified. |
| One self-declared review could unlock quality metrics | Added persisted `UNREVIEWED → REVIEWER_1_COMPLETE → CONSENSUS` or `ADJUDICATION_REQUIRED → ADJUDICATED` governance. Two different declared IDs are required; disagreement needs a distinct adjudicator; only consensus/adjudicated authorized-ad labels are metric-eligible. Self-declared IDs remain explicitly insufficient as production identity. |
| Empty marts could appear healthy | Added distinct `/api/health/live` and fail-closed `/api/health/ready`. Readiness checks required tables and columns, non-empty CFPB and score marts, dependency imports, orphan/unscored records, evidence JSON, CFPB text semantics, and an identifiable snapshot revision. |
| Public APIs/snapshots could expose private review material | The deploy exporter uses explicit public-column allowlists, excludes all review rows, creates empty compatibility tables, and the case API returns only sanitized governance state—not reviewer IDs, notes, or adjudication notes. |
| One request could trigger an excessive paid model batch | Optional LLM assistance is server-disabled by default, denied in public-demo mode, capped at five cases, rate-budgeted, time-bounded, and safely empty without a key. UI copy reports the actual disabled reason and calls the action operator-triggered, not authenticated. |
| Review Queue stale responses could overwrite newer filters | Added request sequencing plus cancellation so only the newest non-aborted response may commit state. |
| Optional boot endpoint failure could kill the shell | Core health/overview render independently; metrics and preview-case failures receive scoped empty/error states. |
| Missing values appeared as measured zero | Shared rendering now preserves unknown values as `—`, `Unavailable`, `Withheld`, or `Insufficient evidence`; measured zero remains zero. |
| Held-out count and old evaluation results could look current | Held-out scenario count comes from the API manifest; edited strategy assumptions mark prior result cards `STALE` until a successful rerun. |
| Held-out copy overclaimed generalization | The 18 scenarios are now a **same-author curated held-out transfer check**, not evidence about unseen or production ads. Both 50.0% category and 72.2% routing results are hard promotion gates. |
| Unknown categories silently inherited deceptive-claims policy | Unknown/unmapped cases now return no category-specific policy match. General FTC guidance, when present, is a separate `GENERAL GUIDANCE · NOT CATEGORY-SPECIFIC` object and trace step. |
| Policy sources/authority were misleading | Replaced the dead FTC fallback with the current official Advertising and Marketing hub, linked landing-page consistency to TikTok's current Ad Format and Functionality policy, and marked the Mandarin evasion taxonomy as an analyst-authored heuristic with a contextual policy-index link—not a TikTok rule. |
| Investigation Desk dumped authority levels together | Preserved the visual shell while adding progressive Source Record → Derived Signal → Policy Reference → Model Suggestion → Human Decision → Audit Trace layers. |
| UW evidence could look like loaded product ads or taxonomy validation | API/UI now say that stored aggregates represent 500 source ads; row-level ads and source media loaded = 0. The category mapping is analyst-authored descriptive alignment only and never promotion-eligible. |
| OCR/ASR adapter implied authenticated upstream provenance | Copy now says provenance-tagged caller-supplied OCR/ASR text; the adapter does not authenticate the upstream and makes no raw-media claim. |
| Availability looked mature from sparse history | Reporting now shows raw/valid/error counts, observation window, last success, latest result, and sample sufficiency. Invalid client measurements are excluded. A percentage is withheld until at least 28 valid observations span at least 28 elapsed days. |
| Monitoring history could not accumulate | The updated workflow restores, appends, caches, and uploads cumulative history. Documentation explicitly says this remote behavior begins only after the work reaches the default branch and a workflow run completes. |
| Vulnerable frontend dependencies | Updated Vite and affected transitive packages; official-registry `npm audit` now reports zero vulnerabilities. Added `certifi` for deterministic external-probe certificate validation. |
| README/public status overclaimed liveness | Removed the live-demo claim and current-state screenshot proof. README states the 402 blocker, directs the interviewer to the verified local demo, and keeps historical screenshots labelled historical. |

## C. Remaining risks

1. **P0 public deployment blocker.** A real `vercel deploy --prod --yes` attempt was rejected before upload with: `Your Team exceeded our fair use limits and has been blocked.` On the final check, both the public root and `/api/health` returned HTTP 402 `DEPLOYMENT_DISABLED`. Recovery requires the Vercel team restriction to be cleared, this worktree to reach the deployment branch, a new production deployment, and independent 200/JSON checks of the root plus `/api/health/live`, `/api/health/ready`, and `/api/health`.
2. **Eight product gates remain HOLD:** held-out category agreement, held-out routing agreement, authorized-ad records, independent authorized-ad labels, label agreement, verified reviewer identity, reviewer-SLA compliance, and policy-owner approval.
3. **No production evidence substitute exists.** The mart has zero authorized platform ads, zero governance-approved enforcement labels, zero row-level UW ads, no advertiser history, and no platform-internal decisions.
4. **Monitoring is immature.** The tracked release snapshot has 4 raw attempts, 3 valid observations, 1 excluded client measurement error, and a 45.86-day window. Because it has fewer than 28 valid observations, observed reachability remains withheld. The latest valid external probe failed with 402.
5. **Production adapters are absent.** Reviewer IDs are locally declared rather than organization-authenticated; feedback storage, assignment SLA, promotion, rollback, and audit-log contracts still need durable deployment-owned adapters.
6. **Remote workflow activation is pending.** The cumulative monitor configuration is only local until committed/pushed to the default branch and exercised by GitHub Actions.
7. **External policy links can drift.** Static tests enforce authority semantics and the corrected canonical URLs, but cannot guarantee future third-party reachability.
8. **Minor technical debt remains.** The Python suite emits one existing Starlette/httpx deprecation warning. A repository-wide Ruff scan also finds six pre-existing notebook import-format issues; the configured CI Ruff scope is clean.

## D. Test/build results

| Verification | Result |
|---|---|
| Python | **113 passed**, 1 existing deprecation warning |
| Frontend logic | **7 passed** |
| Configured CI Ruff scope (`src tests scripts api`) | Passed |
| Prettier | Passed |
| Vite production build | Passed; 5,190 modules transformed |
| Python dependency compatibility | Passed; 61 packages compatible |
| npm audit, official registry | Passed; 0 vulnerabilities |
| GitHub workflow YAML parse | Passed |
| `git diff --check` | Passed |
| Local liveness/readiness/health | HTTP 200; readiness checks all true; snapshot `12618e2fa89f04822e111ab52c77820fdaee63284f9f32d2cebdcaa637b87302` |
| Local browser QA | Command Center, representative case drawer, `SOURCE RECORD` boundary, same-author holdout, and eight-gate Launch Readiness verified in the refreshed in-app preview |
| Public root and health | **HTTP 402 `DEPLOYMENT_DISABLED`** — not claimed healthy |

## E. Files changed

This is the exact current working-tree path list against `origin/main`, including the earlier intentional hardening artifacts recorded in the baseline and preserved during this pass:

```text
.github/workflows/ci.yml
.github/workflows/production-smoke.yml
.python-version
AGENTS.md
README.md
data/deploy/adshield.duckdb
data/policies/ftc_truth_in_advertising.md
data/policies/mandarin_evasion.md
data/policies/tiktok_landing_page.md
data/public_validation/production_availability.json
data/public_validation/uw_bad_ads_summary.json
design-qa.md
docs/BENCHMARK_METHODOLOGY.md
docs/DATA_SCOPE_AND_TRUTH_BOUNDARIES.md
docs/EVALUATION_REPORT.md
docs/EXTERNAL_VALIDATION_UW.md
docs/INTERVIEW_HARDENING_BASELINE_2026-08-31.md
docs/INTERVIEW_HARDENING_REPORT_2026-08-31.md
docs/INTERVIEW_WALKTHROUGH.md
docs/METRIC_DICTIONARY.md
docs/PRODUCTION_GOVERNANCE.md
docs/PRODUCT_ARCHITECTURE.md
docs/PUBLIC_EVIDENCE_REGISTER.md
docs/REAL_ADS_ENRICHMENT.md
docs/RISK_SCORING_METHODOLOGY.md
docs/RISK_TAXONOMY.md
docs/STRATEGY_LIFECYCLE.md
docs/audit-interview-2026-08-04/01-command-center-before.png
docs/audit-interview-2026-08-04/02-investigation-desk-before.png
docs/audit-interview-2026-08-04/03-metric-diagnosis-before.png
docs/audit-interview-2026-08-04/04-launch-readiness-before.png
docs/audit-interview-2026-08-04/05-command-center-after.png
docs/audit-interview-2026-08-04/06-reference-vs-current.png
docs/audit-interview-2026-08-04/07-metric-diagnosis-after.png
docs/audit-interview-2026-08-04/08-launch-readiness-after.png
docs/audit-interview-2026-08-04/09-investigation-desk-after.png
docs/audit-interview-2026-08-04/README.md
docs/screenshots/current-command-center.png
docs/screenshots/current-investigation-desk.png
docs/screenshots/current-metric-diagnosis.png
docs/screenshots/live-command-center.png
package-lock.json
package.json
pyproject.toml
scripts/export_deploy_db.py
scripts/record_availability_probe.py
src/App.jsx
src/analytics/evaluate.py
src/analytics/feature_lift.py
src/analytics/metric_diagnosis.py
src/app/api.py
src/app/repository.py
src/config.py
src/frontendLogic.js
src/frontendLogic.test.js
src/ingest/fetch_uw_bad_ads.py
src/risk/comparison.py
src/risk/evidence_extractor.py
src/risk/governance.py
src/risk/lifecycle.py
src/risk/llm_evaluator.py
src/risk/policy_retriever.py
src/risk/public_evidence.py
src/risk/review_governance.py
src/risk/scoring.py
src/styles.css
src/transform/build_duckdb.py
src/transform/normalize_cfpb.py
tests/test_api.py
tests/test_availability_probe.py
tests/test_comparison.py
tests/test_data_access.py
tests/test_data_contract.py
tests/test_export_deploy_db.py
tests/test_feature_lift.py
tests/test_governance.py
tests/test_health.py
tests/test_lifecycle.py
tests/test_normalize_cfpb.py
tests/test_policies.py
tests/test_public_evidence.py
tests/test_repository.py
tests/test_review_governance_integration.py
tests/test_scoring.py
tests/test_tiktok_ingest.py
uv.lock
```

## F. Recommended 3–5 minute demo sequence

### 0:00–0:40 — Command Center

Say:

> AdShield is a governed case-review prototype, not a TikTok enforcement system. The current mart has 956 CFPB-derived cases—not 956 ads—including 249 source-provided public narratives and 707 generated structured product/issue summaries. It has zero authorized platform ads and zero governance-approved enforcement labels, so these records support descriptive priors and workflow research only.

Point to source retrieval time, score-snapshot time, the authorized-versus-proxy boundary, the same-author held-out check, and production HOLD.

### 0:40–1:10 — Review Queue

Search for and open existing case `cfpb-16303317`.

Say:

> This is an existing CFPB complaint-derived record, not an ad or a verified violation. It surfaced because the deterministic matcher found `loan`, `credit`, and `student loan`, producing a 68.5/100 priority score. That is a review-ordering score, not a 68.5% probability of misconduct.

### 1:10–3:20 — Investigation Desk

1. **Source Record:** the PUBLIC NARRATIVE badge identifies the field CFPB supplied; record provenance is observed, allegations are not verified.
2. **Derived Signal:** authoritative v1 prioritizes review at 68.5. Candidate v2.1 detects legal-discussion context and shows a shadow score of 30.5 with `use as risk prior`; it cannot replace the authoritative route.
3. **Policy Reference:** the links are mapped analyst context, not proof that a platform policy applies. Applicability would require an authorized ad, market, destination, and advertiser context.
4. **Model Suggestion:** no model was run. It is server-disabled by default, bounded when explicitly enabled locally, and cannot change the route or authorize enforcement.
5. **Human Decision:** two different declared IDs are required for consensus; disagreement requires adjudication; local IDs do not prove two independent people.
6. **Audit Trace:** show the full 16-step lineage only on demand.

### 3:20–4:20 — Launch Readiness

Say:

> Launch remains HOLD with eight product-gate blockers. The tuned development regression passes, but the 18 same-author held-out curated scenarios reach only 50.0% category and 72.2% routing agreement. Authorized ads, approved enforcement labels, verified identity, label-agreement evidence, reviewer-SLA evidence, and policy approval are also absent. Separately, the public URL returns 402, so I present only the verified local demo.

Optional 30-second extension: open Metric Diagnosis only if asked about strategy iteration; describe mix-versus-within-segment attribution as descriptive, never causal.

## G. Five adversarial TikTok questions and exact answers

### 1. “These are CFPB complaints, not TikTok ads. Why is this relevant?”

> They are relevant only as public harm vocabulary, descriptive priors, and workflow examples. They cannot establish ad prevalence, policy violation, advertiser misconduct, or an approve/reject label. The source guardrail limits them to analyst research routing.

### 2. “Does 68.5 mean this case is 68.5% likely to violate policy?”

> No. It is an uncalibrated deterministic priority score based on three unique finance-term matches and the complaint-source prior. It determines review order only; it is neither a probability nor an enforcement conclusion.

### 3. “Why are TikTok policies shown if this is only a complaint?”

> They are category-mapped references, not evidence that a policy applies. They show what an analyst might consult if an authorized financial-services ad presented comparable claims. Without the actual ad, market, landing page, and advertiser context, the system makes no applicability or violation claim.

### 4. “Where is the AI if the LLM is disabled?”

> The public decision path shown here is deterministic. The optional LLM is a bounded second-opinion path, not the source of the score and not the decision-maker. I am demonstrating governed model assistance, not claiming that the displayed triage is machine learning or that an LLM validated the case.

### 5. “Why should I trust this system, and can two demo reviewer IDs make it launch-ready?”

> Trust the traceability and the fail-closed controls; do not infer production performance. Self-declared IDs cannot prove two independent humans, the same-author held-out results are below threshold, and authorized ads, approved enforcement labels, verified identity, SLA evidence, and policy approval are absent. Those gaps keep promotion on HOLD.

## H. Positioning statement

> AdShield AI explores the case-level governance layer of ads risk: how reviewers inspect source evidence, policy references, deterministic triage signals, optional model assistance, and human feedback—without allowing complaint-derived priors or model outputs to become automatic enforcement decisions.
