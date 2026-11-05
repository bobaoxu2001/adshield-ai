from __future__ import annotations

import duckdb
import pytest

from scripts import export_deploy_db

_COLUMN_TYPES = {
    "built_at": "TIMESTAMP",
    "case_date": "TIMESTAMP",
    "cfpb_rows": "BIGINT",
    "confidence": "DOUBLE",
    "data_year": "BIGINT",
    "date_received": "TIMESTAMP",
    "eu_total_reach": "BIGINT",
    "has_public_narrative": "BOOLEAN",
    "median_loss_usd": "DOUBLE",
    "needs_human_review": "BOOLEAN",
    "percent_reporting_loss": "DOUBLE",
    "report_count": "BIGINT",
    "risk_score": "DOUBLE",
    "score_rows": "BIGINT",
    "total_loss_usd": "DOUBLE",
}


def _build_source(path) -> None:
    with duckdb.connect(str(path)) as db:
        for table, columns in export_deploy_db.PUBLIC_TABLE_COLUMNS.items():
            definitions = ", ".join(f'"{column}" {_COLUMN_TYPES.get(column, "VARCHAR")}' for column in columns)
            db.execute(f'CREATE TABLE "{table}" ({definitions})')

        db.execute("""
            INSERT INTO cfpb_complaints (
                complaint_id, case_id, product, case_text, has_public_narrative,
                public_narrative, structured_summary, text_kind, source
            ) VALUES (
                'complaint-public-1', 'case-public-1', 'loan', 'Source narrative', true,
                'Source narrative', NULL, 'public_narrative', 'CFPB'
            )
        """)
        db.execute("""
            INSERT INTO ad_risk_scores (
                case_id, language, risk_score, risk_category, severity,
                recommended_action, confidence, needs_human_review, decision_scope,
                engine, source, evidence_json, matched_policy_rule_ids_json
            ) VALUES (
                'case-public-1', 'en', 0.5, 'Unknown / Unmapped', 'medium',
                'escalate', 0.4, true, 'risk_prior', 'deterministic_rules_v1',
                'CFPB', '[]', '[]'
            )
        """)
        db.execute("""
            INSERT INTO deployment_metadata
            VALUES ('snapshot-public-1', current_timestamp, 1, 1, 'public_research_snapshot')
        """)

        # These future-looking columns deliberately live on an otherwise public
        # table. The exporter must still exclude them because it uses a column
        # allowlist rather than SELECT *.
        db.execute("ALTER TABLE ad_risk_scores ADD COLUMN private_reviewer_id VARCHAR")
        db.execute("ALTER TABLE ad_risk_scores ADD COLUMN private_notes VARCHAR")
        db.execute("""
            UPDATE ad_risk_scores
            SET private_reviewer_id = 'reviewer-private-1', private_notes = 'private score note'
        """)

        for statement in export_deploy_db.EMPTY_PRIVATE_REVIEW_TABLE_DDL.values():
            db.execute(statement)
        db.execute("""
            INSERT INTO human_review_feedback
            VALUES ('feedback-private-1', 'case-public-1', 'reject', 'private reviewer note', current_timestamp)
        """)
        db.execute("""
            INSERT INTO reviewer_identity_audit
            VALUES ('feedback-private-1', 'reviewer-private-1', 'reviewer', current_timestamp)
        """)
        db.execute("""
            INSERT INTO review_adjudications
            VALUES (
                'adjudication-private-1', 'case-public-1', 'reject', 'private adjudication note',
                'adjudicator-private-1', 'policy_owner', current_timestamp
            )
        """)
        db.execute("""
            CREATE TABLE review_assignments (
                assignment_id VARCHAR, case_id VARCHAR, reviewer_id VARCHAR, private_notes VARCHAR
            )
        """)
        db.execute("""
            INSERT INTO review_assignments
            VALUES ('assignment-private-1', 'case-public-1', 'reviewer-private-1', 'private assignment note')
        """)
        db.execute("""
            CREATE TABLE review_labels (
                label_id VARCHAR, case_id VARCHAR, reviewer_id VARCHAR, decision VARCHAR, private_notes VARCHAR
            )
        """)
        db.execute("""
            INSERT INTO review_labels
            VALUES ('label-private-1', 'case-public-1', 'reviewer-private-1', 'reject', 'private label note')
        """)


def _column_names(db: duckdb.DuckDBPyConnection, table: str) -> list[str]:
    return [str(row[0]) for row in db.execute(f'DESCRIBE "{table}"').fetchall()]


def test_public_export_keeps_public_columns_and_empties_all_private_review_data(tmp_path, monkeypatch) -> None:
    source = tmp_path / "local.duckdb"
    target = tmp_path / "public.duckdb"
    _build_source(source)
    monkeypatch.setattr(export_deploy_db, "SOURCE", source)
    monkeypatch.setattr(export_deploy_db, "TARGET", target)

    assert export_deploy_db.export() == target

    with duckdb.connect(str(target), read_only=True) as db:
        assert db.execute("SELECT case_id, text_kind FROM cfpb_complaints").fetchall() == [
            ("case-public-1", "public_narrative")
        ]
        assert _column_names(db, "cfpb_complaints") == list(
            export_deploy_db.PUBLIC_TABLE_COLUMNS["cfpb_complaints"]
        )
        assert _column_names(db, "ad_risk_scores") == list(
            export_deploy_db.PUBLIC_TABLE_COLUMNS["ad_risk_scores"]
        )
        assert "private_reviewer_id" not in _column_names(db, "ad_risk_scores")
        assert "private_notes" not in _column_names(db, "ad_risk_scores")

        private_relations = {
            "human_review_feedback",
            "reviewer_identity_audit",
            "review_adjudications",
            "reviewer_feedback",
        }
        relations = {str(row[0]) for row in db.execute("SHOW TABLES").fetchall()}
        assert private_relations.issubset(relations)
        assert {"review_assignments", "review_labels"}.isdisjoint(relations)
        assert all(db.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0] == 0 for table in private_relations)
        assert db.execute("SELECT snapshot_revision FROM deployment_metadata").fetchall() == [
            ("snapshot-public-1",)
        ]
        assert _column_names(db, "review_adjudications") == [
            "adjudication_id",
            "case_id",
            "adjudicated_decision",
            "notes",
            "adjudicator_id",
            "adjudicator_role",
            "created_at",
        ]


def test_export_fails_before_replacing_snapshot_when_public_contract_is_stale(tmp_path, monkeypatch) -> None:
    source = tmp_path / "stale-local.duckdb"
    target = tmp_path / "existing-public.duckdb"
    _build_source(source)
    with duckdb.connect(str(source)) as db:
        db.execute("ALTER TABLE cfpb_complaints DROP COLUMN text_kind")
    with duckdb.connect(str(target)) as db:
        db.execute("CREATE TABLE existing_snapshot (revision VARCHAR)")
        db.execute("INSERT INTO existing_snapshot VALUES ('preserve-me')")
    monkeypatch.setattr(export_deploy_db, "SOURCE", source)
    monkeypatch.setattr(export_deploy_db, "TARGET", target)

    with pytest.raises(ValueError, match="cfpb_complaints missing columns: text_kind"):
        export_deploy_db.export()

    with duckdb.connect(str(target), read_only=True) as db:
        assert db.execute("SELECT revision FROM existing_snapshot").fetchall() == [("preserve-me",)]
