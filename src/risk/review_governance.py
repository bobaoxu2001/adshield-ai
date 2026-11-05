from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import duckdb

UNREVIEWED = "UNREVIEWED"
REVIEWER_1_COMPLETE = "REVIEWER_1_COMPLETE"
CONSENSUS = "CONSENSUS"
ADJUDICATION_REQUIRED = "ADJUDICATION_REQUIRED"
ADJUDICATED = "ADJUDICATED"

GOVERNANCE_APPROVED_STATES = frozenset({CONSENSUS, ADJUDICATED})
METRIC_LABEL_DECISIONS = frozenset({"approve", "reject", "false positive", "false negative"})


def ensure_review_tables(db: duckdb.DuckDBPyConnection) -> None:
    """Create durable attribution/adjudication tables for a writable local mart."""
    db.execute("""
        CREATE TABLE IF NOT EXISTS reviewer_identity_audit (
          feedback_id VARCHAR PRIMARY KEY,
          reviewer_id VARCHAR NOT NULL,
          reviewer_role VARCHAR NOT NULL,
          recorded_at TIMESTAMP NOT NULL
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS review_adjudications (
          adjudication_id VARCHAR PRIMARY KEY,
          case_id VARCHAR NOT NULL,
          adjudicated_decision VARCHAR NOT NULL,
          notes VARCHAR,
          adjudicator_id VARCHAR NOT NULL,
          adjudicator_role VARCHAR NOT NULL,
          created_at TIMESTAMP NOT NULL
        )
    """)


def review_tables_available(db: duckdb.DuckDBPyConnection) -> bool:
    present = {str(row[0]) for row in db.execute("SHOW TABLES").fetchall()}
    return {"human_review_feedback", "reviewer_identity_audit", "review_adjudications"}.issubset(present)


def _attributed_reviews(db: duckdb.DuckDBPyConnection, case_id: str) -> list[dict[str, object]]:
    if not review_tables_available(db):
        return []
    cursor = db.execute("""
        SELECT f.feedback_id, f.reviewer_decision, f.created_at,
               i.reviewer_id, i.reviewer_role
        FROM human_review_feedback f
        JOIN reviewer_identity_audit i USING (feedback_id)
        WHERE f.case_id = ?
        ORDER BY f.created_at, f.feedback_id
    """, [case_id])
    columns = [item[0] for item in cursor.description]
    rows = [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]
    # Historical dirty data cannot manufacture a second reviewer: only the first attributed
    # submission from each distinct reviewer participates in governance state.
    unique: dict[str, dict[str, object]] = {}
    for row in rows:
        unique.setdefault(str(row["reviewer_id"]), row)
    return list(unique.values())


def review_snapshot(db: duckdb.DuckDBPyConnection, case_id: str) -> dict[str, object]:
    reviews = _attributed_reviews(db, case_id)
    adjudication = None
    if review_tables_available(db):
        adjudication = db.execute("""
            SELECT adjudicated_decision
            FROM review_adjudications
            WHERE case_id = ?
            ORDER BY created_at DESC, adjudication_id DESC
            LIMIT 1
        """, [case_id]).fetchone()

    if adjudication:
        state = ADJUDICATED
        decision = str(adjudication[0])
    elif not reviews:
        state = UNREVIEWED
        decision = None
    elif len(reviews) == 1:
        state = REVIEWER_1_COMPLETE
        decision = None
    else:
        decisions = {str(item["reviewer_decision"]) for item in reviews}
        if len(decisions) == 1:
            state = CONSENSUS
            decision = decisions.pop()
        else:
            state = ADJUDICATION_REQUIRED
            decision = None

    return {
        "state": state,
        "submitted_review_count": len(reviews),
        "governance_approved": state in GOVERNANCE_APPROVED_STATES,
        "decision": decision,
    }


def reviewer_has_submitted(db: duckdb.DuckDBPyConnection, case_id: str, reviewer_id: str) -> bool:
    return any(str(item["reviewer_id"]) == reviewer_id for item in _attributed_reviews(db, case_id))


def reviewer_ids(db: duckdb.DuckDBPyConnection, case_id: str) -> frozenset[str]:
    return frozenset(str(item["reviewer_id"]) for item in _attributed_reviews(db, case_id))


def governance_approved_labels(db: duckdb.DuckDBPyConnection) -> list[dict[str, str]]:
    """Return only consensus/adjudicated labels; raw feedback is never an evaluation label."""
    if not review_tables_available(db):
        return []
    case_ids = [str(row[0]) for row in db.execute("""
        SELECT DISTINCT f.case_id
        FROM human_review_feedback f
        JOIN reviewer_identity_audit i USING (feedback_id)
    """).fetchall()]
    labels = []
    for case_id in case_ids:
        snapshot = review_snapshot(db, case_id)
        decision = snapshot["decision"]
        if snapshot["governance_approved"] and decision in METRIC_LABEL_DECISIONS:
            labels.append({"case_id": case_id, "decision": str(decision), "state": str(snapshot["state"])})
    return labels
