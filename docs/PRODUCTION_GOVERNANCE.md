# Production Governance Contract

AdShield separates three decisions that are often incorrectly collapsed:

1. **Does the candidate improve on a curated regression set?** Benchmark Lab.
2. **Is there authorized evidence to evaluate production behavior?** Authorized-data and independent-label gates.
3. **May a named operator change the enforced version?** RBAC promotion service.

## Default-deny role contract

The following permissions are implemented and tested as an in-memory domain contract. They are not a claim that the public demo has authenticated operators or a connected authorization adapter.

| Role | Allowed operations |
|---|---|
| Reviewer | Submit one attributed label for an assigned case |
| Senior reviewer | Submit and adjudicate disagreeing labels |
| Queue manager | Assign at least two distinct reviewers; read SLA state |
| Policy owner | Adjudicate and approve promotion evidence |
| Release manager | Execute promotion or rollback after all gates pass |
| Auditor | Read audit and SLA evidence |

Reviewer identity is required. The local adapter accepts declared identity and role headers for product testing; those headers are not authentication. Production must derive actor identity and roles from a verified identity provider. A role without an explicit permission is denied.

## Independent ground truth

- Each eligible ad is assigned to at least two distinct reviewers.
- Peer decisions remain hidden until the minimum label count is met.
- Matching labels reach consensus; disagreement requires attributed adjudication.
- Existing single-reviewer product feedback is never reclassified as independent ground truth.
- Label agreement is unavailable until enough eligible assignments exist.

## SLA measurement contract

When connected to a durable assignment store, the SLA service can read assignment, due, and submission timestamps and report open, overdue, due-within-15-minutes, and completed-on-time measures. The current public snapshot has no such adapter or production reviewer-assignment history. Local request latency and illustrative reviewer capacity do not count as production SLA evidence.

## Promotion and rollback

Promotion requires all of the following:

- development-regression category, routing, and exception-routing agreement at or above 90%;
- held-out category and routing agreement at or above 90%;
- at least 100 authorized ad records and 100 independently labeled ads;
- independent label agreement at or above 85%;
- 100% reviewer identity coverage;
- observed SLA compliance at or above 95%;
- policy-owner approval;
- a release manager and non-empty reason.

In the tested in-memory domain contract, a successful promotion records the previous active version. Rollback requires the release-manager role and a reason, restores that version, and records an event for the process lifetime. A production claim requires a release adapter and durable append-only audit sink; historical decisions must never be rewritten.

## Current deployment truth

The configured public Vercel deployment is currently unavailable: the root and API returned HTTP 402 `DEPLOYMENT_DISABLED` on 2026-08-31. A Vercel `Ready` build record is not proof of public reachability. Even after that account/team restriction is cleared, the read-only snapshot contains zero authorized Meta ads, zero governance-approved enforcement labels, no advertiser history, no production reviewer assignments, and no policy-owner approval. Candidate v2.1 passes the curated benchmark gate, while the overall production decision correctly remains **HOLD**.

The public demo also loads aggregate participant-perception evidence from the University of Washington CHI 2021 Ad Perceptions dataset: 500 real web ads, 1,025 reported annotators, and 5,104 rating observations. The AdShield category mapping is analyst-authored; the resulting descriptive alignment remains `informative_only` and does not satisfy authorized-ad, independent enforcement-label, label-agreement, identity, or reviewer-SLA promotion checks.

An official TikTok Commercial Content API raw-page connector is implemented with the `research.adlib.basic` contract. It remains zero-record and fail-closed without an approved research token, and it is not yet normalized into the product mart even when a token is present. No scraper or fallback record is substituted. The updated scheduled workflow is configured to restore, append, and save cumulative external liveness/readiness observations, but that remote behavior does not activate until these changes reach the default branch and a workflow run completes. Reachability remains withheld as "Insufficient monitoring history" until at least 28 valid observations span at least 28 days, and it always remains separate from reviewer decision SLA.

The domain service and tests are implemented. A real production deployment must connect them to an identity provider, governed warehouse or transactional store, encrypted secrets, retention policy, and durable append-only audit sink.
