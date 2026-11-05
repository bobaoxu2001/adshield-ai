# Interview hardening baseline — 2026-08-31

Verdict before this pass: **HOLD**.

This snapshot was recorded before implementation. Existing tracked and untracked work from the earlier interview-hardening pass is intentional and must be preserved.

## Evidence baseline

- Branch and revision: `main` at `46af31c9c4d298eb7c35fae558ffe09d87a67fcf`, matching `origin/main`.
- Working tree already contained 16 modified tracked files plus the earlier walkthrough, audit screenshots/report, and two test files as untracked work. Nothing was discarded.
- Current mart: 956 CFPB-derived cases, of which **249 contain public consumer narratives** and **707 use generated structured product/issue summaries**; 956 score rows; 0 authorized platform ads; 0 reviewer-feedback rows.
- Local baseline: 83 Python tests passed; Ruff passed; Prettier passed; Vite production build passed; Python dependency compatibility passed; `git diff --check` passed.
- Dependency baseline: the official npm registry reported three high-severity advisories affecting Vite 6.4.2 and transitive PostCSS/Nanoid versions. The configured npm mirror cannot serve audit requests.
- Public baseline: the advertised root and `/api/health` both returned HTTP 402 with `x-vercel-error: DEPLOYMENT_DISABLED`. Vercel still described the mapped production deployment as `Ready`, so the public failure occurs before application code runs and is an account/team deployment restriction.

## Requested finding map

| Area | Baseline status | Evidence |
|---|---|---|
| CFPB narrative semantics | **Partial / critical gap** | `has_public_narrative` is normalized, but repository/API/UI drop it and call all 956 records narratives. |
| Reviewer governance | **Partial / critical gap** | Two-reviewer consensus logic exists only in memory; persisted evaluation can use one latest self-declared review. |
| Liveness vs readiness | **Open** | `/api/health` always returns `status=ok`; readiness checks only table names and can accept empty marts. |
| Public reviewer-note privacy | **Open latent leak** | Deploy export includes feedback and unauthenticated case detail returns full notes; the current snapshot happens to contain zero feedback. |
| Optional model-call control | **Partial** | Calls are opt-in and time-bounded, but an unauthenticated request can request up to 20 paid calls when a key exists. |
| Unknown policy retrieval | **Partial / misleading fallback** | Unknown cases route to review, but policy retrieval silently attaches deceptive-claims rules. |
| Availability reporting | **Open** | The product reads one stale July success; scheduled runs upload isolated artifacts and do not accumulate history. GitHub shows seven consecutive 402 failures after the last success on 2026-08-28. |
| Review Queue race | **Open** | Debounce exists, but older in-flight responses can overwrite newer filters. |
| Boot failure isolation | **Partial** | Per-page errors are isolated, but one optional boot request failure replaces the entire shell. |
| Missing values | **Open** | Shared percent, KPI, cost, and evidence rendering converts unknown values into measured zero. |
| Held-out count | **Open** | `18` is hard-coded in multiple frontend/documentation locations despite a backend `scenario_count`. |
| Strategy Evaluation freshness | **Open** | Editing assumptions leaves previous result cards looking current. |
| Investigation Desk hierarchy | **Open** | All 16 trace steps render at once; the requested evidence/signal/policy/model/human/audit layers are not progressively disclosed. |
| Interview demo path | **Partial** | Core surfaces exist, but the canonical walkthrough does not prioritize Command Center → Review Queue → Investigation Desk → Launch Readiness. |

## Existing strengths to preserve

- React/Vite + FastAPI/DuckDB local demo is functional and visually aligned with the locked Command Center reference.
- Deterministic scoring is authoritative; optional model output is already described as non-binding and is absent without a key.
- CFPB/FTC/UW public evidence is already separated from authorized-ad enforcement truth at several key surfaces.
- Launch Readiness already fails closed at `HOLD` because authorized ads, governance-approved labels, organization-owned reviewer identity, mature monitoring evidence, and policy-owner approval are absent.
- The case drawer already has dialog focus management, Escape handling, and explicit complaint-prior scope copy.

## Implementation boundary

This pass will harden provenance, governance, readiness, privacy, cost control, policy selection, frontend correctness, monitoring, and the 3–5 minute interview flow. It will not fabricate labels or metrics, introduce a new product shell, or claim the disabled public deployment is healthy.
