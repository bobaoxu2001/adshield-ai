from types import SimpleNamespace

import duckdb
import pytest
from fastapi.testclient import TestClient

from src.analytics import evaluate
from src.app import repository
from src.app.api import app


def _governed_db(path) -> None:
    with duckdb.connect(str(path)) as db:
        db.execute("""
            CREATE TABLE cfpb_complaints (
              case_id VARCHAR, case_text VARCHAR, product VARCHAR, issue VARCHAR, state VARCHAR,
              source_url VARCHAR, has_public_narrative BOOLEAN, public_narrative VARCHAR,
              structured_summary VARCHAR, text_kind VARCHAR, retrieved_at TIMESTAMP
            )
        """)
        db.execute("""
            CREATE TABLE ads AS SELECT
              'meta-1'::VARCHAR case_id, 'guaranteed investment return'::VARCHAR ad_text,
              'Public advertiser'::VARCHAR advertiser_name, 'https://example.test/ad'::VARCHAR source_url,
              TIMESTAMP '2026-01-01 00:00:00' retrieved_at
        """)
        db.execute("""
            CREATE TABLE ad_risk_scores AS SELECT
              'meta-1'::VARCHAR case_id, 'en'::VARCHAR "language", 0.9::DOUBLE risk_score,
              'Deceptive / Misleading Claims'::VARCHAR risk_category, 'critical'::VARCHAR severity,
              'Category-specific public guidance.'::VARCHAR policy_rationale,
              'hard reject'::VARCHAR recommended_action, 0.9::DOUBLE confidence,
              'Reviewable triage signal.'::VARCHAR business_impact_note, false::BOOLEAN needs_human_review,
              'ad_triage'::VARCHAR decision_scope, 'deterministic_rules_v1'::VARCHAR engine,
              'Meta'::VARCHAR "source", DATE '2026-01-01' case_date, TIMESTAMP '2026-01-01 00:00:00' evaluated_at,
              '[]'::VARCHAR evidence_json, '[]'::VARCHAR matched_policy_rule_ids_json,
              'category_specific_match'::VARCHAR policy_selection_status,
              'Explicit category mapping.'::VARCHAR policy_selection_explanation
        """)
        db.execute("""
            CREATE TABLE policy_rules (
              rule_id VARCHAR, category VARCHAR, title VARCHAR, summary VARCHAR,
              source_name VARCHAR, source_url VARCHAR, last_checked VARCHAR
            )
        """)
        db.execute("""
            CREATE TABLE human_review_feedback (
              feedback_id VARCHAR, case_id VARCHAR, reviewer_decision VARCHAR,
              notes VARCHAR, created_at TIMESTAMP
            )
        """)


def _patch_settings(monkeypatch, path) -> None:
    settings = SimpleNamespace(db_path=path, feedback_writable=True)
    monkeypatch.setattr(repository, "settings", settings)
    monkeypatch.setattr(evaluate, "settings", settings)


def test_one_review_is_withheld_and_two_distinct_agreeing_reviews_reach_consensus(tmp_path, monkeypatch) -> None:
    db_path = tmp_path / "reviews.duckdb"
    _governed_db(db_path)
    _patch_settings(monkeypatch, db_path)

    first = repository.save_feedback("meta-1", "reject", "private first note", reviewer_id="reviewer-1")
    assert first["review_governance"]["state"] == "REVIEWER_1_COMPLETE"
    with pytest.raises(ValueError, match="only one independent review"):
        repository.save_feedback("meta-1", "reject", reviewer_id="reviewer-1")
    withheld = evaluate.evaluation_metrics()
    assert withheld["precision"] is None
    assert withheld["f1"] is None
    assert withheld["label_note"] == "Performance metrics withheld — insufficient governance-approved ground truth."

    second = repository.save_feedback("meta-1", "reject", "private second note", reviewer_id="reviewer-2")
    assert second["review_governance"]["state"] == "CONSENSUS"
    available = evaluate.evaluation_metrics()
    assert available["labeled_cases"] == 1
    assert available["precision"] == 1.0
    assert available["recall"] == 1.0
    assert available["f1"] == 1.0


def test_disagreement_requires_distinct_adjudicator_and_public_detail_is_sanitized(tmp_path, monkeypatch) -> None:
    db_path = tmp_path / "adjudication.duckdb"
    _governed_db(db_path)
    _patch_settings(monkeypatch, db_path)

    repository.save_feedback("meta-1", "reject", "SECRET-REVIEW-ONE", reviewer_id="reviewer-1")
    second = repository.save_feedback("meta-1", "approve", "SECRET-REVIEW-TWO", reviewer_id="reviewer-2")
    assert second["review_governance"]["state"] == "ADJUDICATION_REQUIRED"
    assert evaluate.evaluation_metrics()["precision"] is None
    with pytest.raises(ValueError, match="distinct"):
        repository.adjudicate_feedback(
            "meta-1", "reject", "self adjudication", adjudicator_id="reviewer-1", adjudicator_role="senior_reviewer"
        )

    resolved = repository.adjudicate_feedback(
        "meta-1", "reject", "SECRET-ADJUDICATION", adjudicator_id="adjudicator-3", adjudicator_role="senior_reviewer"
    )
    assert resolved["review_governance"]["state"] == "ADJUDICATED"
    assert evaluate.evaluation_metrics()["f1"] == 1.0

    detail = repository.case_detail("meta-1")
    assert detail is not None
    assert detail["review_governance"]["state"] == "ADJUDICATED"
    assert detail["review_governance"]["decision"] == "reject"
    serialized = str(detail)
    for secret in ("SECRET-REVIEW-ONE", "SECRET-REVIEW-TWO", "SECRET-ADJUDICATION", "reviewer-1", "reviewer-2", "adjudicator-3"):
        assert secret not in serialized
    assert "feedback" not in detail
    response = TestClient(app).get("/api/cases/meta-1")
    assert response.status_code == 200
    for secret in ("SECRET-REVIEW-ONE", "SECRET-REVIEW-TWO", "SECRET-ADJUDICATION", "reviewer-1", "reviewer-2", "adjudicator-3"):
        assert secret not in response.text
