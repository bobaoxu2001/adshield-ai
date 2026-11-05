"""Export the minimum public, read-only DuckDB snapshot used by Vercel.

The local mart may contain reviewer decisions, notes, and identities.  Those rows
are deliberately outside the public deployment contract: the export copies only
explicitly approved public columns and creates empty review tables for runtime
schema compatibility.
"""

from pathlib import Path

import duckdb

from src.config import ROOT
from src.transform.lifecycle_tables import seed_lifecycle_tables

SOURCE = ROOT / "data" / "processed" / "adshield.duckdb"
TARGET = ROOT / "data" / "deploy" / "adshield.duckdb"
PUBLIC_TABLE_COLUMNS = {
    "cfpb_complaints": (
        "complaint_id",
        "case_id",
        "date_received",
        "product",
        "sub_product",
        "issue",
        "sub_issue",
        "case_text",
        "has_public_narrative",
        "public_narrative",
        "structured_summary",
        "text_kind",
        "state",
        "submitted_via",
        "timely_response",
        "source",
        "source_url",
        "retrieval_path",
        "retrieved_at",
        "created_at",
    ),
    "ftc_fraud_categories": (
        "record_id",
        "granularity",
        "category",
        "state",
        "report_count",
        "percent_reporting_loss",
        "total_loss_usd",
        "median_loss_usd",
        "data_year",
        "source",
        "source_url",
        "retrieved_at",
        "created_at",
    ),
    "ads": (
        "ad_id",
        "case_id",
        "ad_text",
        "advertiser_id",
        "advertiser_name",
        "created_at",
        "delivery_start",
        "delivery_stop",
        "platforms",
        "ad_snapshot_url",
        "country",
        "ad_type",
        "keyword",
        "languages",
        "eu_total_reach",
        "source",
        "source_url",
        "retrieved_at",
    ),
    "ad_risk_scores": (
        "case_id",
        "language",
        "risk_score",
        "risk_category",
        "severity",
        "policy_rationale",
        "policy_selection_status",
        "policy_selection_explanation",
        "recommended_action",
        "confidence",
        "business_impact_note",
        "needs_human_review",
        "decision_scope",
        "engine",
        "source",
        "case_date",
        "evaluated_at",
        "evidence_json",
        "matched_policy_rule_ids_json",
    ),
    "policy_rules": (
        "rule_id",
        "category",
        "title",
        "summary",
        "source_name",
        "source_url",
        "last_checked",
        "authority_scope",
    ),
    "deployment_metadata": (
        "snapshot_revision",
        "built_at",
        "cfpb_rows",
        "score_rows",
        "source_kind",
    ),
}

# These tables exist in the public snapshot only so read-only runtime queries have
# a stable schema.  Their local rows are never exported.
EMPTY_PRIVATE_REVIEW_TABLE_DDL = {
    "human_review_feedback": """
        CREATE TABLE human_review_feedback (
            feedback_id VARCHAR PRIMARY KEY,
            case_id VARCHAR NOT NULL,
            reviewer_decision VARCHAR NOT NULL,
            notes VARCHAR,
            created_at TIMESTAMP NOT NULL
        )
    """,
    "reviewer_identity_audit": """
        CREATE TABLE reviewer_identity_audit (
            feedback_id VARCHAR PRIMARY KEY,
            reviewer_id VARCHAR NOT NULL,
            reviewer_role VARCHAR NOT NULL,
            recorded_at TIMESTAMP NOT NULL
        )
    """,
    "review_adjudications": """
        CREATE TABLE review_adjudications (
            adjudication_id VARCHAR PRIMARY KEY,
            case_id VARCHAR NOT NULL,
            adjudicated_decision VARCHAR NOT NULL,
            notes VARCHAR,
            adjudicator_id VARCHAR NOT NULL,
            adjudicator_role VARCHAR NOT NULL,
            created_at TIMESTAMP NOT NULL
        )
    """,
}


def _validate_public_contract() -> None:
    """Fail clearly when the local mart cannot satisfy the public contract."""
    problems: list[str] = []
    with duckdb.connect(str(SOURCE), read_only=True) as source:
        source_tables = {str(row[0]) for row in source.execute("SHOW TABLES").fetchall()}
        for table, required_columns in PUBLIC_TABLE_COLUMNS.items():
            if table not in source_tables:
                problems.append(f"missing table {table}")
                continue
            actual_columns = {str(row[0]) for row in source.execute(f'DESCRIBE "{table}"').fetchall()}
            missing_columns = [column for column in required_columns if column not in actual_columns]
            if missing_columns:
                problems.append(f"{table} missing columns: {', '.join(missing_columns)}")
    if problems:
        details = "; ".join(problems)
        raise ValueError(
            "Local mart does not satisfy the public deployment export contract: "
            f"{details}. Rebuild the local mart before exporting."
        )


def _assert_private_review_tables_empty(output: duckdb.DuckDBPyConnection, table_names: set[str]) -> None:
    leaked = [
        table
        for table in sorted(table_names)
        if int(output.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]) != 0
    ]
    if leaked:
        raise RuntimeError(f"Refusing to publish reviewer data from: {', '.join(leaked)}")


def export() -> Path:
    if not SOURCE.exists():
        raise FileNotFoundError("Build the local mart before exporting the Vercel snapshot.")
    _validate_public_contract()
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    temporary_target = TARGET.with_name(f".{TARGET.name}.tmp")
    temporary_target.unlink(missing_ok=True)
    try:
        with duckdb.connect(str(temporary_target)) as output:
            source_path = str(SOURCE).replace("'", "''")
            output.execute(f"ATTACH '{source_path}' AS source (READ_ONLY)")
            for table, columns in PUBLIC_TABLE_COLUMNS.items():
                projection = ", ".join(f'"{column}"' for column in columns)
                output.execute(f'CREATE TABLE "{table}" AS SELECT {projection} FROM source."{table}"')
            for statement in EMPTY_PRIVATE_REVIEW_TABLE_DDL.values():
                output.execute(statement)
            output.execute("DETACH source")
            seed_lifecycle_tables(output)
            private_tables = set(EMPTY_PRIVATE_REVIEW_TABLE_DDL) | {"reviewer_feedback"}
            _assert_private_review_tables_empty(output, private_tables)
            output.execute("VACUUM")
        temporary_target.replace(TARGET)
    finally:
        temporary_target.unlink(missing_ok=True)
    return TARGET


if __name__ == "__main__":
    print(export())
