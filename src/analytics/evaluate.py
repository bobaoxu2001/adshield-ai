from __future__ import annotations

from datetime import UTC, datetime

import duckdb

from src.config import settings
from src.risk.review_governance import governance_approved_labels


def evaluation_metrics() -> dict[str, object]:
    if not settings.db_path.exists():
        return {"status": "unavailable", "reason": "DuckDB mart not built"}
    with duckdb.connect(str(settings.db_path), read_only=True) as db:
        counts = db.execute("""
            SELECT count(*) scored,
                   count(*) FILTER (WHERE needs_human_review) review_cases,
                   count(*) FILTER (WHERE NOT needs_human_review AND source = 'Meta') auto_cases,
                   count(*) FILTER (WHERE coalesce(evidence_json, '[]') <> '[]') evidence_cases
            FROM ad_risk_scores
        """).fetchone()
        feedback_count = int(db.execute("SELECT count(*) FROM human_review_feedback").fetchone()[0])
        approved_labels = governance_approved_labels(db)
        usable: list[tuple[float, str]] = []
        if approved_labels:
            by_case = {item["case_id"]: item["decision"] for item in approved_labels}
            placeholders = ", ".join("?" for _ in by_case)
            rows = db.execute(f"""
                SELECT case_id, risk_score
                FROM ad_risk_scores
                WHERE source = 'Meta' AND decision_scope = 'ad_triage'
                  AND case_id IN ({placeholders})
            """, list(by_case)).fetchall()
            usable = [(float(score), by_case[str(case_id)]) for case_id, score in rows]
        eligible_feedback_count = len(usable)
    scored, review_cases, auto_cases, evidence_cases = map(int, counts)
    if not scored:
        return {"status": "unavailable", "reason": "No cases scored"}
    result: dict[str, object] = {
        "status": "available",
        "scored_cases": scored,
        "escalation_rate": round(review_cases / scored, 3),
        "auto_decision_coverage": round(auto_cases / scored, 3),
        "evidence_extraction_completeness": round(evidence_cases / scored, 3),
        "estimated_review_minutes_saved": auto_cases * 3,
        "labeled_cases": eligible_feedback_count,
        "total_feedback_events": feedback_count,
        "precision": None,
        "recall": None,
        "f1": None,
        "evaluation_status": "withheld",
        "label_note": "Performance metrics withheld — insufficient governance-approved ground truth.",
        "governance_requirement": "Two distinct attributed reviewers must agree, or a distinct authorized adjudicator must resolve disagreement, on an authorized ad-triage case.",
    }
    if usable:
        predicted = [float(score) >= 0.65 for score, _ in usable]
        actual = [decision in {"reject", "false negative"} for _, decision in usable]
        tp = sum(pred and truth for pred, truth in zip(predicted, actual, strict=True))
        fp = sum(pred and not truth for pred, truth in zip(predicted, actual, strict=True))
        fn = sum(not pred and truth for pred, truth in zip(predicted, actual, strict=True))
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        result.update({
            "precision": round(precision, 3),
            "recall": round(recall, 3),
            "f1": round(f1, 3),
            "evaluation_status": "available",
            "label_note": "Metrics use governance-approved consensus or adjudicated labels on authorized ad-triage cases; complaint priors and single reviews are excluded.",
        })
    return result


def _comparison_section() -> str:
    from src.risk.comparison import rule_vs_llm_comparison

    comparison = rule_vs_llm_comparison(limit=5)
    if comparison.get("status") != "available":
        return (
            "The deterministic rules engine is the default and is evaluated for every case. "
            "A sample comparison could not be generated because the DuckDB mart is not built; "
            "run `make ingest && make transform` first.\n"
        )
    lines = [comparison.get("note", ""), ""]
    if comparison.get("llm_available") and comparison.get("llm_requested"):
        lines.append(f"LLM comparison model: `{comparison.get('llm_model')}`. ")
        rate = comparison.get("category_agreement_rate")
        if rate is not None:
            lines.append(f"Category agreement on the sample: **{rate:.0%}**.")
        lines.append("")
        lines.append("| Case | Source | Rule category → action | LLM category → action | Category match |")
        lines.append("|---|---|---|---|---|")
        for case in comparison["cases"]:
            det = case["deterministic"]
            llm = case.get("llm") or {}
            match = "—" if case.get("category_agreement") is None else ("✅" if case["category_agreement"] else "⚠️")
            lines.append(
                f"| {case['case_id']} | {case['source']} | {det['risk_category']} → {det['recommended_action']} | "
                f"{llm.get('risk_category', 'n/a')} → {llm.get('recommended_action', 'n/a')} | {match} |"
            )
    elif comparison.get("llm_available"):
        lines.append(
            "Model assistance is server-enabled locally, but the report does not trigger paid calls. "
            "Run the bounded comparison through the explicit local operator action when needed."
        )
    else:
        lines.append("Sampled deterministic decisions (the authoritative default). The LLM column is intentionally")
        lines.append("empty because model assistance is server-disabled or no key is configured — nothing is fabricated.")
        lines.append("")
        lines.append("| Case | Source | Rule category | Severity | Rule action | LLM (optional) |")
        lines.append("|---|---|---|---|---|---|")
        for case in comparison["cases"]:
            det = case["deterministic"]
            lines.append(
                f"| {case['case_id']} | {case['source']} | {det['risk_category']} | {det['severity']} | "
                f"{det['recommended_action']} | not run |"
            )
    return "\n".join(lines) + "\n"


def write_report() -> None:
    result = evaluation_metrics()
    metrics = "\n".join(f"- **{key.replace('_', ' ').title()}:** {value}" for key, value in result.items())
    text = f"""# Evaluation Report

Generated: {datetime.now(UTC).isoformat()}

This report is calculated from the current local DuckDB mart. It never substitutes fabricated labels. Precision, recall, and F1 remain unavailable until governance-approved consensus or adjudicated authorized-ad labels exist; one ordinary review is insufficient.

## Current deterministic workflow

{metrics}

## Rule vs. LLM comparison

The deterministic rules engine (`deterministic_rules_v1`) is the authoritative default and is evaluated for every case. An optional comparison through `src/risk/llm_evaluator.py` requires `ADSHIELD_LLM_ASSISTANCE_ENABLED=true`, a configured `OPENAI_API_KEY`, and an explicit operator-triggered local request. Public-demo mode denies model calls, the batch is bounded to five cases, and no paid call is made by default. The local prototype does not authenticate that POST action; deployment-owned authorization remains required before any hosted enablement. The same contract powers the dashboard's `/api/llm-comparison` panel.

{_comparison_section()}
## Interpretation limits

CFPB complaints are not verified examples of policy-violating ads, and FTC rows are aggregates. These sources provide consumer-harm priors and vocabulary, not ground-truth ad enforcement labels. Human review remains required for ambiguous decisions.
"""
    (settings.root / "docs" / "EVALUATION_REPORT.md").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    write_report()
