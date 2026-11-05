# Prototype Instructions

Run the local server yourself and open the preview in the in-app browser. Do not give the user server-start instructions when you can run it.

Before making substantial visual changes, use the Product Design plugin's `get-context` skill when the visual source is unclear or no longer matches the current goal. When the user gives durable prototype-specific design feedback, preferences, or decisions, record them in `AGENTS.md`.

When implementing from a selected generated mock, treat that image as the source of truth for layout, component anatomy, density, spacing, color, typography, visible content, and hierarchy.

## Locked product direction

- Primary visual target: `docs/screenshots/reference-command-center.png`.
- Preserve the Command Center shell, navy navigation rail, provenance-first overview, restrained semantic colors, and dense operations tables.
- Include the Investigation Desk case detail workflow and Risk Intelligence metric-diagnosis views.
- Never introduce synthetic production/dashboard data. Empty states must be explicit, and every displayed metric must come from ingested public records or reviewer feedback.
- Keep public ad-perception research in `external_independent_validation`; it may inform analysis but must never satisfy authorized-ad or enforcement-label promotion gates.
- Interview role: AdShield AI is a secondary technical deep dive after the primary RiskRCA demo for TikTok Monetization Risk Strategy & Operations. It is not the lead demo and must remain explainable in 3–5 minutes.
- Interview positioning: this product explores the case-level governance layer of ads risk—source evidence, policy references, deterministic triage signals, optional model assistance, and human feedback—without allowing proxy data or model output to become automatic enforcement.
- Prioritize epistemic honesty, evidence provenance, human authority, governance, and auditability over AI novelty.
- Keep the primary walkthrough to Command Center → Review Queue → one existing case in Investigation Desk → Launch Readiness. Preserve the current shell; do not create a separate fake interview product.
- Investigation Desk should progressively separate Source Evidence, Deterministic Signals, Policy Reference, Optional Model Assistance, Reviewer Decision, and Audit Trace. Make source fact, derived signal, model suggestion, and human decision visually distinct.
- Optional model assistance is always non-authoritative and disabled by default in the public demo. The LLM is never the final decision-maker.

## Evidence discipline

- Optimize visible proof for ambiguous-risk structuring, metric attribution, feature differentiation, AI-assisted operations, human feedback loops, reviewer productivity, bilingual market nuance, and revenue-versus-control tradeoffs.
- Keep complaint-derived priors separate from ad enforcement actions. Never describe pinyin, homophone, multimodal, or automation capabilities beyond what the implementation and tests prove.
- CFPB complaint data may construct descriptive risk priors and workflow examples, but it is not ad-level enforcement ground truth. Public consumer narratives and generated structured complaint summaries must remain explicitly distinguishable in the model, API, UI, and documentation.
- One ordinary or self-declared review must never unlock precision, recall, F1, ground-truth, or promotion claims. Only governance-approved consensus or adjudicated labels may enter evaluation.
- Prefer no category-specific policy match over a misleading fallback. Unknown or unmapped cases must remain explicit and fail closed.
