# AdShield AI — 3–5 minute interview walkthrough

Use AdShield only as the **secondary technical deep dive after RiskRCA** for a TikTok Monetization Risk Strategy & Operations interview. Do not tour every page. The point is case-level governance: what is observed, what is derived, what a model may suggest, who may decide, and why missing evidence keeps the system fail-closed.

## 0:00–0:45 — Command Center: establish authority before metrics

Open **Command Center**.

> AdShield explores the case-level governance layer of ads risk: how a reviewer inspects source evidence, policy references, deterministic triage signals, optional model assistance, and human feedback without allowing proxy data or an LLM to become an automatic enforcement decision.

Point to source scope, dataset freshness, authorized-versus-proxy evidence, and production **HOLD**.

> This snapshot has zero authorized platform ads. CFPB complaints construct descriptive risk priors and workflow examples; they are not ad-level enforcement ground truth. The API calculates the current split directly from the mart: some cases contain source-provided public consumer narratives, while the remainder use clearly labelled structured product/issue summaries.

## 0:45–1:20 — Review Queue: explain why one real record surfaced

Open **Review Queue**, search for `cfpb-16303317`, and select that existing public-narrative case.

Point to:

- deterministic priority/routing;
- evidence availability and completeness;
- the **PUBLIC NARRATIVE** or **STRUCTURED SUMMARY** badge;
- category and confidence boundaries;
- the absence of any automatic enforcement implication.

> This existing CFPB-derived record surfaced because the deterministic matcher found `loan`, `credit`, and `student loan`, producing a 68.5/100 priority score. That is a review-ordering score, not a 68.5% probability of misconduct. The PUBLIC NARRATIVE badge means CFPB supplied the narrative field; it does not verify the allegations inside it.

## 1:20–3:30 — Investigation Desk: six layers, six authority levels

Keep the same case open and move through the progressive sections in order.

### A. Source Evidence — SOURCE RECORD

> This is the source-provided narrative field used by scoring; product, issue, state, and date remain separate metadata. Its provenance is explicit. What is established is the existence and provenance of the record, not the truth of the complainant's allegations. A structured complaint summary is never displayed as a consumer narrative, and a CFPB record never becomes an ad.

### B. Deterministic Signals — DERIVED SIGNAL

> The authoritative strategy maps the three matched finance terms to research-prior review at 68.5. Candidate v2.1 detects legal-discussion context and shows a shadow score of 30.5 with `use as risk prior`; it cannot replace the authoritative route. Both are deterministic derivations, not proof of a violation or a causal conclusion.

### C. Policy Reference — REFERENCE, NOT VERDICT

> Policy retrieval supplies source-linked context for the mapped category; it does not prove that any platform policy applies to this complaint. Applicability would require an authorized ad, market, destination evidence, and advertiser context. If the category is unknown, the system prefers no category-specific match over silently inheriting deceptive-claims policy. Any general guidance is labelled separately.

### D. Optional Model Assistance — MODEL SUGGESTION

> Model assistance is server-disabled by default, disabled in the public demo, bounded when explicitly enabled locally, and always non-authoritative. The deterministic trace and case review still work without a key.

### E. Reviewer Decision — HUMAN DECISION

> The domain contract requires two different reviewer IDs for consensus and sends disagreement to adjudication, but local IDs are self-declared and cannot prove two different people. Production metrics therefore remain blocked until reviewer identity comes from deployment-owned authentication; only then may consensus or adjudicated authorized-ad labels enter precision, recall, or F1.

### F. Audit Trace — REPRODUCIBILITY

> The full trace is available on demand rather than dumped into the first view. It records source scope, derivations, policy selection, strategy version, model-call status, and governance state without exposing private reviewer notes in the public API.

## 3:30–4:30 — Launch Readiness: close on HOLD

Open **Launch Readiness**.

> The strongest decision in this project is not to ship. Launch Readiness has eight product-gate blockers: the same-author held-out scenario checks are below threshold, and the system lacks authorized platform ads, governance-approved enforcement labels, label-agreement evidence, organization-verified identities, reviewer-SLA evidence, and policy-owner approval. Separately, the public URL and monitoring history remain release/demo blockers. Promotion therefore fails closed with explicit missing evidence and owners.

If asked about availability:

> The configured Vercel URL currently returns 402 `DEPLOYMENT_DISABLED`, so I do not present it as live. Local interview mode is verified. Monitoring reports observation count, window, last success, and latest result, and withholds a reliability percentage until at least 28 valid observations span at least 28 days.

## Optional 30-second extension — metric diagnosis

Open **Metric Diagnosis** only if the interviewer asks how the workflow moves from a case to strategy operations.

> I separate sample-composition movement from within-segment-rate movement across comparable windows. That is descriptive attribution, not causal inference. Support gates prevent a one-off feature from becoming a strategy headline, and any candidate change remains shadow-only until governance gates pass.

## Likely adversarial questions

### Why use CFPB complaints in an ads-risk project?

They provide public harm vocabulary, descriptive priors, and review-workflow examples when authorized platform data is unavailable. Source scope is enforced: a complaint can prioritize analyst research but cannot approve, reject, or label an ad.

### Are the 956 records all consumer narratives?

No. The current tracked mart has 956 CFPB-derived cases: 249 include public consumer narratives and 707 use generated structured product/issue summaries. The application derives those counts from the database and labels every case accordingly.

### Where is the AI if the LLM is off?

The product is an AI-assisted, governed workflow, not an LLM demo. Deterministic evidence extraction, triage, policy retrieval, metric diagnosis, and shadow evaluation work without a model. The optional LLM is a bounded second opinion and never the decision-maker.

### Can one reviewer create ground truth?

No single declared reviewer ID can do so: the first input moves the case only to `REVIEWER_1_COMPLETE`, a different ID is required for consensus, and disagreement moves to `ADJUDICATION_REQUIRED`. But the local adapter does not prove those IDs belong to two people, so it demonstrates the state machine rather than production ground truth. Verified organizational identity remains a launch gate.

### Why is Launch Readiness still HOLD?

Because public complaints, external perception studies, curated benchmarks, a local reviewer ID, and isolated reachability checks do not substitute for authorized ads, independent enforcement labels, verified identity, mature monitoring evidence, and policy-owner approval.

## Claims to avoid

- “These are TikTok ads” or “the system detected 956 bad ads.”
- “All 956 CFPB cases are public narratives.”
- “The risk score is a violation probability.”
- “One reviewer supplied ground truth.”
- “The LLM decides enforcement.”
- “The curated benchmark is production accuracy.”
- “The public probe proves an SLA.”
- “A Vercel `Ready` record means the disabled URL is healthy.”
