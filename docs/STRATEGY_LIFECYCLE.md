# Strategy Lifecycle

## States

`draft → shadow → enforced → paused`

The repository ships two immutable versions:

- `STRAT-COMMERCIAL-RISK@1.0.0`: enforced and authoritative.
- `STRAT-COMMERCIAL-RISK@2.1.0-candidate`: remediated shadow candidate and non-authoritative.

Each version records owner, thresholds, policy packs, market/language scope, reviewer capacity, latency guardrail, effective date, change reason, and rollback target.

## Promotion contract

A candidate may be promoted only after scoped benchmark review, shadow disagreement inspection, source-boundary verification, reviewer-capacity assessment, at least 100 authorized ad records, at least 100 governance-approved consensus or adjudicated labels, 85% label agreement, 100% reviewer identity coverage, 95% observed reviewer-SLA compliance, policy-owner approval, and an explicit release-manager action. The public-demo configuration never promotes automatically.

Shadow results are stored separately with both actions, candidate score, disagreement flag, and evaluated time. The repository implements and tests the RBAC promotion/rollback state machine: failed checks deny promotion, a successful promotion records the previous active version, and rollback restores it with an attributed reason and audit event. The public Vercel configuration is read-only, but current reachability is documented separately and is never inferred from a `Ready` build record; a production deployment still needs governed identity and durable audit-storage adapters.

The tested domain contract keeps peer labels blind until two different declared reviewer IDs submit. Agreement closes the in-memory task and disagreement requires a declared senior-reviewer or policy-owner role to adjudicate. Those IDs are not authentication and do not prove two people. A production deployment must bind the same state machine to verified identities and a durable assignment store; only then may reviewer-SLA monitoring be calculated from persisted assignment and submission timestamps. Illustrative throughput measurements never count as reviewer-SLA evidence.
