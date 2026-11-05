import json

from src.analytics.feature_lift import calculate_feature_lift


def _row(score: float, *terms: str) -> dict[str, object]:
    return {
        "risk_score": score,
        "evidence_json": json.dumps([{"term": term} for term in terms]),
    }


def test_one_off_lift_is_labeled_low_support_and_cannot_lead() -> None:
    rows = [_row(0.7, "one-off", "supported")]
    rows.extend(_row(0.7, "supported") for _ in range(2))
    rows.extend(_row(0.2, "supported") for _ in range(25))
    rows.extend(_row(0.2, "background") for _ in range(40))

    result = calculate_feature_lift(rows)

    assert result[0]["term"] == "supported"
    assert result[0]["support_status"] == "meets_support_floor"
    one_off = next(row for row in result if row["term"] == "one-off")
    assert one_off["support_status"] == "low_support"
    assert "too few observations" in one_off["support_note"]


def test_feature_lift_reports_total_and_high_priority_support() -> None:
    result = calculate_feature_lift([_row(0.8, "loan"), _row(0.1, "loan")])
    assert result[0]["cases"] == 2
    assert result[0]["high_risk_cases"] == 1
    assert result[0]["support_status"] == "low_support"
