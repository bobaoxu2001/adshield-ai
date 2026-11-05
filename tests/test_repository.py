from types import SimpleNamespace

import duckdb
import pytest

from src.app import repository


def _repository_db(path) -> None:
    with duckdb.connect(str(path)) as db:
        db.execute("""
            CREATE TABLE cfpb_complaints AS SELECT
              'cfpb-late-900'::VARCHAR case_id, 'ordinary complaint text'::VARCHAR case_text,
              'loan'::VARCHAR product, 'billing'::VARCHAR issue, 'CA'::VARCHAR state,
              'https://example.test'::VARCHAR source_url, true::BOOLEAN has_public_narrative,
              'ordinary complaint text'::VARCHAR public_narrative,
              NULL::VARCHAR structured_summary, 'public_narrative'::VARCHAR text_kind,
              TIMESTAMP '2026-01-01 00:00:00' retrieved_at
        """)
        db.execute("""
            CREATE TABLE ads (
              case_id VARCHAR, ad_text VARCHAR, advertiser_name VARCHAR, source_url VARCHAR,
              retrieved_at TIMESTAMP
            )
        """)
        db.execute("""
            CREATE TABLE ad_risk_scores (
              case_id VARCHAR, source VARCHAR, case_date DATE, language VARCHAR, risk_score DOUBLE,
              risk_category VARCHAR, severity VARCHAR, recommended_action VARCHAR,
              needs_human_review BOOLEAN, decision_scope VARCHAR, confidence DOUBLE
            )
        """)
        db.execute("""
            INSERT INTO ad_risk_scores VALUES (
              'cfpb-late-900', 'CFPB', DATE '2026-01-01', 'en', 0.5,
              'Financial Scam / High-Risk Financial Services', 'medium', 'use as risk prior',
              true, 'risk_prior', 0.7
            )
        """)
        db.execute("""
            CREATE TABLE human_review_feedback (
              feedback_id VARCHAR, case_id VARCHAR, reviewer_decision VARCHAR, notes VARCHAR, created_at TIMESTAMP
            )
        """)


def test_case_id_search_uses_the_complete_server_query(tmp_path, monkeypatch) -> None:
    db_path = tmp_path / "repo.duckdb"
    _repository_db(db_path)
    monkeypatch.setattr(repository, "settings", SimpleNamespace(db_path=db_path))
    assert repository.case_count(search="late-900") == 1
    assert repository.cases(search="late-900")[0]["case_id"] == "cfpb-late-900"


def test_feedback_rejects_unknown_case_id(tmp_path, monkeypatch) -> None:
    db_path = tmp_path / "repo.duckdb"
    _repository_db(db_path)
    monkeypatch.setattr(repository, "settings", SimpleNamespace(db_path=db_path))
    with pytest.raises(LookupError):
        repository.save_feedback("missing", "approve", reviewer_id="reviewer-1")


def test_public_demo_feedback_is_read_only(tmp_path, monkeypatch) -> None:
    db_path = tmp_path / "repo.duckdb"
    _repository_db(db_path)
    monkeypatch.setattr(repository, "settings", SimpleNamespace(db_path=db_path, feedback_writable=False))
    with pytest.raises(PermissionError, match="read-only"):
        repository.save_feedback("cfpb-late-900", "relevant prior", reviewer_id="reviewer-1")


def test_cfpb_feedback_rejects_enforcement_decisions_server_side(tmp_path, monkeypatch) -> None:
    db_path = tmp_path / "repo.duckdb"
    _repository_db(db_path)
    monkeypatch.setattr(repository, "settings", SimpleNamespace(db_path=db_path, feedback_writable=True))
    with pytest.raises(ValueError, match="not permitted"):
        repository.save_feedback("cfpb-late-900", "reject", reviewer_id="reviewer-1")
    saved = repository.save_feedback("cfpb-late-900", "relevant prior", reviewer_id="reviewer-1")
    assert saved["reviewer_decision"] == "relevant prior"
    assert saved["review_governance"]["state"] == "REVIEWER_1_COMPLETE"
    assert "reviewer_id" not in saved


def test_case_detail_fetches_single_case_with_trace() -> None:
    """case_detail resolves one case directly (no full-table scan) and attaches its trace."""
    from src.app import repository
    sample = repository.cases(limit=1)
    assert sample, "expected at least one scored case in the mart"
    case_id = sample[0]["case_id"]
    detail = repository.case_detail(case_id)
    assert detail is not None
    assert detail["case_id"] == case_id
    assert detail["decision_trace"]["steps"]
    assert "candidate" in detail["shadow_evaluation"]
    assert repository.case_detail("does-not-exist") is None


def test_overview_never_sums_mixed_granularity_records() -> None:
    """Case-level records and FTC aggregate rows are reported separately, never added.

    Each FTC row summarizes many thousands of consumer reports, so a combined total would
    describe neither population. The old `total_real_records` field summed both and is gone.
    """
    from src.app import repository
    data = repository.overview()
    assert "total_real_records" not in data, "the mixed-granularity total must not return"
    case_level = data["case_level_records"]
    aggregate_rows = data["aggregate_reference_rows"]
    assert case_level == data["cases_analyzed"], "every case-level record should be scored"
    assert aggregate_rows > 0
    ftc_source = next(s for s in data["sources"] if s["key"] == "ftc")
    assert ftc_source["records"] == aggregate_rows
    assert "not case records" in ftc_source["detail"]


def test_cfpb_text_origin_survives_repository_list_and_detail() -> None:
    rows = repository.cases(limit=1000)
    public = next(item for item in rows if item["has_public_narrative"])
    summary = next(item for item in rows if not item["has_public_narrative"])
    assert public["text_kind"] == "public_narrative"
    assert public["text_label"] == "Public consumer narrative"
    assert public["public_narrative"]
    assert public["structured_summary"] is None
    assert summary["text_kind"] == "structured_summary"
    assert summary["text_label"] == "Structured complaint summary"
    assert summary["public_narrative"] is None
    assert summary["structured_summary"]
    detail = repository.case_detail(summary["case_id"])
    assert detail is not None
    assert detail["has_public_narrative"] is False
    assert detail["structured_summary"] == summary["structured_summary"]


def test_overview_cfpb_text_counts_are_dynamic_from_the_database() -> None:
    data = repository.overview()
    with duckdb.connect(str(repository.settings.db_path), read_only=True) as db:
        expected = db.execute("""
            SELECT count(*), count(*) FILTER (WHERE has_public_narrative),
                   count(*) FILTER (WHERE NOT has_public_narrative)
            FROM cfpb_complaints
        """).fetchone()
    assert (
        data["cfpb_derived_cases"],
        data["cfpb_public_narrative_cases"],
        data["cfpb_structured_summary_cases"],
    ) == expected
    assert data["cfpb_derived_cases"] == data["cfpb_public_narrative_cases"] + data["cfpb_structured_summary_cases"]


def test_unknown_case_detail_has_no_category_specific_policy_fallback() -> None:
    rows = repository.cases(category="Uncategorized / Needs Review", limit=1)
    assert rows
    detail = repository.case_detail(rows[0]["case_id"])
    assert detail is not None
    assert detail["policies"] == []
    assert detail["policy_selection"]["status"] == "no_category_specific_match"
    assert detail["policy_selection"]["matched_rule_ids"] == []
    assert detail["general_policy_guidance"]
    assert detail["general_policy_guidance"][0]["selection_scope"] == "general_non_category_specific"


def test_system_provenance_states_model_and_tiktok_controls() -> None:
    provenance = repository.system_provenance()
    controls = " ".join(provenance["controls"]).lower()
    assert "server enablement" in controls
    assert "operator-triggered local request" in controls
    assert "disabled in public-demo mode" in controls
    assert "rate-budgeted" in controls
    authorized_scope = provenance["data_scopes"]["authorized_public_ads"].lower()
    assert "meta creatives" in authorized_scope
    assert "tiktok raw-page" in authorized_scope
    assert "not yet normalized" in authorized_scope


def test_launch_readiness_keeps_uw_aggregates_distinct_from_ad_records() -> None:
    evidence = repository.launch_readiness()["public_evidence"]
    assert evidence["source_ads_represented_in_aggregates"] == 500
    assert evidence["row_level_ad_records"] == 0
    assert evidence["evidence_scope"] == "derived_aggregate_only"
    assert "no row-level ads" in evidence["why"].lower()
