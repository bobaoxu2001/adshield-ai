import pandas as pd

from src.risk.scoring import score_case
from src.risk.taxonomy import CATEGORY_NAMES
from src.transform.build_duckdb import _validation


def test_required_score_contract() -> None:
    columns = {
        "case_id", "language", "risk_score", "risk_category", "severity", "policy_rationale",
        "recommended_action", "confidence", "business_impact_note", "needs_human_review",
    }
    actual = score_case("contract", "guaranteed loan", "loan", "meta").to_dict()
    assert columns.issubset(actual)
    assert actual["decision_scope"] == "ad_triage"
    assert "Financial Scam / High-Risk Financial Services" in CATEGORY_NAMES


def test_empty_cfpb_and_score_frames_fail_build_validation() -> None:
    cfpb = pd.DataFrame(columns=[
        "case_id", "has_public_narrative", "public_narrative", "structured_summary",
    ])
    ads = pd.DataFrame(columns=["ad_id", "case_id", "ad_text"])
    scores = pd.DataFrame(columns=[
        "case_id", "source", "risk_score", "risk_category", "evidence_json",
        "matched_policy_rule_ids_json", "evaluated_at",
    ])
    result = _validation(cfpb, ads, scores)
    assert result["cfpb_rows_present"] is False
    assert result["scores_present"] is False
    assert result["passed"] is False
