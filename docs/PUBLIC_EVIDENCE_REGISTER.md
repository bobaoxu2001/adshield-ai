# Public Evidence Register

AdShield AI uses public evidence only when the label meaning, access authority, and permitted claim remain attached to the record. Public availability is not treated as permission to relabel a dataset or bypass a production control.

## Integrated now: UW CHI 2021 Ad Perceptions

The University of Washington Security and Privacy Lab publishes a research dataset of 500 real web advertisements labeled by 1,025 participants. Each ad has at least 10 independent ratings and opinion-label distributions including deceptive, clickbait, manipulative, trustworthy, unclear, and distasteful.

AdShield verifies the frozen source file at commit `9dd424e1ed4ec6a781d25f0d4a3ba97fbe3c3e40` and records its SHA-256 hash. The deployed product contains only derived aggregate statistics:

- 500 real web ads;
- 1,025 reported unique annotators;
- 5,104 rating observations;
- annotator-share and majority counts for six opinion labels;
- top researcher-generated content labels.

The source repository exposes no separate license file at the pinned commit. AdShield therefore does not redistribute screenshots, participant comments, participant context, raw responses, or row-level labels. The source remains the University of Washington [dataset page](https://badads.cs.washington.edu/datasets.html) and [research repository](https://github.com/eric-zeng/chi-bad-ads-data).

### Claim boundary

These are independent participant perceptions of real web ads. They are not:

- TikTok ads;
- platform enforcement actions;
- policy-violation ground truth;
- advertiser account history;
- evidence for production precision, recall, false-positive rate, or false-negative rate.

The dataset adds external participant-perception context under an analyst-authored category mapping and
has `promotion_gate_effect: informative_only`. It does not independently validate a taxonomy ranking.

## Approval-gated raw connector: TikTok Commercial Content API

`src/ingest/fetch_tiktok_commercial_ads.py` implements TikTok's official `POST /v2/research/adlib/ad/query/` contract with the `research.adlib.basic` scope. It requests public ad dates, status, status statement, image/video URLs, reach, and public advertiser metadata, follows the API's `search_id` pagination, and stores token-free raw pages plus a manifest.

This is not yet an end-to-end product ingestion path: TikTok raw pages are not normalized into `ads.parquet` or loaded into the DuckDB product mart. The UI therefore reports zero TikTok product records even if a research token is configured.

Without an approved `TIKTOK_RESEARCH_ACCESS_TOKEN`, it writes `skipped_approval_token_required`, returns zero records, and never substitutes scraped or fabricated ads. API access is public-facing but approval-gated; a qualifying research application is still required.

## Identity is not a public-data problem

A public list of people cannot prove who performed a production review. Production identity must come from an organization-owned identity provider that cryptographically verifies the user and maps governed role claims. The public deployment therefore keeps identity status `not_configured`; declared local reviewer IDs are not described as authentication.

## CFPB text provenance

The current tracked mart contains 956 CFPB-derived cases. Of those, 249 contain a source-provided public consumer narrative and 707 have no public narrative; those 707 are represented by a generated structured complaint summary assembled from product, issue, and sub-issue fields. Runtime APIs calculate the split directly from the mart and attach `has_public_narrative`, a mutually exclusive text kind, and provenance copy to every case.

Both text kinds are complaint-derived priors, not advertisements or enforcement labels. Generated summaries are never displayed or counted as consumer narratives.

## SLA evidence must be observed here

The updated `Production evidence monitor` workflow is configured to check separate liveness and readiness endpoints plus benchmark and public-evidence contracts every six hours. It restores the most recent history, appends the new result even when the probe fails, and uploads a cumulative timestamped artifact. That behavior remains local configuration until these changes reach the default branch and a workflow run completes. Those observations measure external API reachability only.

Reviewer decision SLA requires real persisted assignment, due, submission, and adjudication timestamps. It cannot be borrowed from another public service. AdShield reports **Insufficient monitoring history** and withholds the reachability percentage until at least 28 valid observations span at least 28 days; even then it is an observed reachability rate, never a contractual SLA. The configured public deployment returned 402 `DEPLOYMENT_DISABLED` during the 2026-08-31 verification and is not described as live.
