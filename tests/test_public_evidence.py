from datetime import UTC, datetime, timedelta

from src.risk.public_evidence import _availability_summary, public_evidence_registry
from src.risk.taxonomy import CATEGORY_NAMES


def test_uw_perception_by_category_is_present_and_sane() -> None:
    uw = public_evidence_registry()["uw_summary"]
    rows = uw["perception_by_content_category"]
    assert rows, "expected per-category perception rows"
    # Every reported category meets the minimum-cell size and carries bounded shares.
    for row in rows:
        assert row["ad_count"] >= 15
        for key in ("mean_deceptive_share", "mean_clickbait_share", "mean_manipulative_share"):
            assert 0.0 <= row[key] <= 1.0
    # Rows are ordered by perceived deception + clickbait (descending).
    scores = [row["mean_deceptive_share"] + row["mean_clickbait_share"] for row in rows]
    assert scores == sorted(scores, reverse=True)


def test_uw_taxonomy_alignment_maps_to_real_categories() -> None:
    uw = public_evidence_registry()["uw_summary"]
    mapped = {row["mapped_risk_category"] for row in uw["perception_by_content_category"] if row["mapped_risk_category"]}
    assert mapped, "expected at least one UW category mapped to the taxonomy"
    assert mapped.issubset(set(CATEGORY_NAMES))
    # The analyst-authored mapping must resolve only to real taxonomy categories.
    aligned = uw["taxonomy_alignment"]["risk_relevant_mapped_categories"]
    assert "Health / Weight Loss / Pharmaceuticals Risk" in aligned
    assert "Deceptive / Misleading Claims" in aligned


def test_uw_alignment_confers_no_promotion_eligibility() -> None:
    """External perception evidence must never read as enforcement ground truth."""
    uw = public_evidence_registry()["uw_summary"]
    assert uw["promotion_gate_effect"] == "informative_only"
    readout = uw["taxonomy_alignment"]["readout"].lower()
    method = uw["taxonomy_alignment"]["method"].lower()
    assert "analyst-authored mapping" in method
    assert "does not validate a taxonomy ranking" in readout
    assert "not per-ad enforcement" in readout


def test_public_evidence_does_not_claim_row_level_ads_are_loaded() -> None:
    registry = public_evidence_registry()
    answer = registry["answer"]["real_public_ads"].lower()
    assert "aggregate evidence only" in answer
    assert "no row-level ads loaded" in answer


def test_availability_is_withheld_until_count_and_window_are_sufficient() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    short_window = {
        "observations": [
            {"checked_at": (start + timedelta(hours=index)).isoformat(), "passed": True}
            for index in range(28)
        ]
    }
    insufficient = _availability_summary(short_window)
    assert insufficient["observation_count"] == 28
    assert insufficient["observation_window"]["days"] < 2
    assert insufficient["sample_sufficient"] is False
    assert insufficient["observed_reachability"] is None
    assert insufficient["status_label"] == "Insufficient monitoring history"

    mature = {
        "observations": [
            {"checked_at": (start + timedelta(days=index)).isoformat(), "passed": index != 9}
            for index in range(29)
        ]
    }
    summary = _availability_summary(mature)
    assert summary["observation_window"]["days"] == 28
    assert summary["sample_sufficient"] is True
    assert summary["observed_reachability"] == round(28 / 29, 4)
    assert summary["latest_probe_result"] == "passed"
    assert summary["last_successful_probe"]["passed"] is True


def test_current_single_observation_never_reports_sla_style_percentage() -> None:
    monitoring = public_evidence_registry()["availability_monitoring"]
    assert monitoring["sample_sufficient"] is False
    assert monitoring["observed_reachability"] is None
    assert monitoring["observed_availability"] is None
    assert monitoring["history_source"] == "release_frozen_tracked_snapshot"
    assert monitoring["cumulative_history_location"] == "GitHub Actions run artifacts"
    assert monitoring["live_sync"] is False
    assert monitoring["snapshot_as_of"] == monitoring["latest_probe"]["checked_at"]
    assert "not live monitoring state" in monitoring["claim_boundary"]


def test_monitoring_client_error_is_excluded_from_valid_probe_count() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    payload = {
        "observations": [
            {"checked_at": start.isoformat(), "passed": False, "measurement_valid": True},
            {
                "checked_at": (start + timedelta(hours=1)).isoformat(),
                "passed": False,
                "measurement_valid": False,
            },
        ]
    }
    summary = _availability_summary(payload)
    assert summary["raw_observation_count"] == 2
    assert summary["valid_observation_count"] == 1
    assert summary["measurement_error_count"] == 1
    assert summary["latest_probe"]["checked_at"] == start.isoformat()
