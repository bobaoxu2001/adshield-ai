# Metric Dictionary

| Metric | Definition | Decision use | Limitation |
|---|---|---|---|
| Case-level records | CFPB-derived cases + optional authorized Meta ads | Provenance and reviewable-case coverage | CFPB public narratives and generated structured summaries are counted separately; neither is an ad |
| Aggregate reference rows | FTC Consumer Sentinel breakdown rows (29 category + 54 state) | Category and geographic priors | Each row summarizes many thousands of reports. Never added to case-level records, and the two breakdowns overlap, so they are never summed with each other either |
| Cases analyzed | CFPB complaint-derived cases + Meta ads scored | Workflow throughput | CFPB cases are risk priors, not ad violations |
| High-risk rate | Share of scores ≥ 0.65 | Queue planning | Rule threshold, not ground-truth prevalence |
| Review queue size | Cases with `needs_human_review=true` | Staffing and backlog | Depends on confidence/routing policy |
| Estimated minutes saved | Meta ad cases with `needs_human_review=false` × 3 minutes | Directional efficiency | Assumption, clearly labeled estimate; zero for complaint-only queues |
| Feature lift | High-risk term prevalence divided by all-case prevalence | Monitor risk-driving terms | Descriptive and partly endogenous to rules |
| Escalation rate | Human-review recommendations / scored cases | Automation risk appetite | Lower is not automatically better |
| Auto-decision coverage | Actual-ad cases with `needs_human_review=false` / all scored cases | Review capacity | Does not equal correctness; complaint priors are never automation-eligible |
| Evidence completeness | Cases with ≥1 extracted phrase / scored cases | Explanation coverage | Product/source priors may score without a phrase |
| Precision / Recall / F1 | Calculated only from governance-approved consensus or adjudicated authorized-ad labels | Quality management | Unavailable after one review, while reviewers disagree, or when only complaint-prior feedback exists |
| Anomaly flag | Absolute daily volume z-score ≥ 2 | Investigate spikes | Sensitive to sparse dates and sampling |
