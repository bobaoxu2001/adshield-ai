from __future__ import annotations

import importlib.util
import json
import math
import re
import time
import uuid
from collections import Counter
from datetime import UTC, datetime
from itertools import combinations

import duckdb

from src.analytics.evaluate import evaluation_metrics
from src.analytics.metric_diagnosis import metric_diagnosis
from src.config import settings
from src.risk.comparison import rule_vs_llm_comparison
from src.risk.evidence_extractor import CURATED_HOMOPHONE_VARIANTS, extract_evidence, extract_multimodal_text_evidence
from src.risk.governance import Actor, PromotionEvidence, promotion_readiness, require_permission
from src.risk.lifecycle import (
    CANDIDATE_STRATEGY,
    CURRENT_STRATEGY,
    HOLDOUT_BENCHMARK_CASES,
    POLICY_PACKS,
    RISK_EXCEPTIONS,
    RISK_SIGNALS,
    RISK_TAXONOMY,
    STRATEGIES,
    curated_advertiser_profiles,
    decision_trace,
    preview_candidate_strategy,
    run_benchmark,
    strategy_evaluation,
)
from src.risk.policy_retriever import general_policy_guidance, retrieve_policy_rules
from src.risk.public_evidence import public_evidence_registry
from src.risk.review_governance import (
    ADJUDICATION_REQUIRED,
    METRIC_LABEL_DECISIONS,
    REVIEWER_1_COMPLETE,
    UNREVIEWED,
    ensure_review_tables,
    review_snapshot,
    reviewer_has_submitted,
    reviewer_ids,
)
from src.risk.scoring import score_case
from src.risk.taxonomy import MANDARIN_TERMS

VALID_DECISIONS = frozenset({
    "approve", "reject", "escalate", "wrong category", "false positive", "false negative",
    "relevant prior", "not relevant", "needs specialist review",
})

REQUIRED_TABLES = frozenset({
    "cfpb_complaints", "ftc_fraud_categories", "ads", "ad_risk_scores", "policy_rules",
    "risk_taxonomy_versions", "risk_signals", "risk_exceptions", "policy_packs",
    "strategy_versions", "curated_benchmark_cases", "strategy_shadow_results",
    "human_review_feedback", "reviewer_identity_audit", "review_adjudications", "deployment_metadata",
})

REQUIRED_COLUMNS = {
    "cfpb_complaints": frozenset({
        "case_id", "case_text", "has_public_narrative", "public_narrative",
        "structured_summary", "text_kind", "retrieved_at",
    }),
    "ftc_fraud_categories": frozenset({"record_id", "category", "report_count", "retrieved_at"}),
    "ads": frozenset({"case_id", "ad_text", "source_url", "retrieved_at"}),
    "ad_risk_scores": frozenset({
        "case_id", "source", "risk_score", "risk_category", "decision_scope",
        "evidence_json", "matched_policy_rule_ids_json", "policy_selection_status", "evaluated_at",
    }),
    "policy_rules": frozenset({"rule_id", "category", "source_url", "last_checked"}),
    "risk_taxonomy_versions": frozenset({"category_id", "name", "version", "status"}),
    "risk_signals": frozenset({"signal_id", "category_id", "enabled", "version"}),
    "risk_exceptions": frozenset({"exception_id", "status", "version"}),
    "policy_packs": frozenset({"policy_pack_id", "status", "version", "data_scope"}),
    "strategy_versions": frozenset({"version_id", "status", "authoritative"}),
    "curated_benchmark_cases": frozenset({"scenario_id", "data_scope", "expected_category", "expected_routing"}),
    "strategy_shadow_results": frozenset({"shadow_result_id", "case_id", "candidate_strategy_version"}),
    "human_review_feedback": frozenset({"feedback_id", "case_id", "reviewer_decision", "notes", "created_at"}),
    "reviewer_identity_audit": frozenset({"feedback_id", "reviewer_id", "reviewer_role", "recorded_at"}),
    "review_adjudications": frozenset({
        "adjudication_id", "case_id", "adjudicated_decision", "notes",
        "adjudicator_id", "adjudicator_role", "created_at",
    }),
    "deployment_metadata": frozenset({"snapshot_revision", "built_at", "cfpb_rows", "score_rows", "source_kind"}),
}

RUNTIME_DEPENDENCIES = ("duckdb", "fastapi", "pydantic")

_CASE_TEXTS = """
    WITH case_texts AS (
      SELECT case_id, case_text, product, issue, state, 'CFPB' source_name, source_url,
             has_public_narrative, public_narrative, structured_summary, text_kind, retrieved_at
      FROM cfpb_complaints
      UNION ALL
      SELECT case_id, ad_text, 'Commercial ad', advertiser_name, NULL, 'Meta', source_url,
             NULL::BOOLEAN, NULL::VARCHAR, NULL::VARCHAR, 'authorized_ad_creative', retrieved_at
      FROM ads
    )
"""

_CASE_PROJECTION = """
    s.case_id, s.source, s.case_date, s.language, s.risk_score, s.risk_category,
    s.severity, s.recommended_action, s.needs_human_review, s.decision_scope, s.confidence,
    c.case_text, c.product, c.issue, c.state, c.source_url, c.retrieved_at,
    coalesce(c.has_public_narrative, false) has_public_narrative,
    c.public_narrative, c.structured_summary, c.text_kind,
    CASE c.text_kind
      WHEN 'public_narrative' THEN 'Public consumer narrative'
      WHEN 'structured_summary' THEN 'Structured complaint summary'
      ELSE 'Authorized ad creative'
    END text_label,
    CASE c.text_kind
      WHEN 'public_narrative' THEN 'Original public consumer complaint narrative published by the CFPB; descriptive research evidence only, not ad-level enforcement ground truth.'
      WHEN 'structured_summary' THEN 'Deterministically generated from CFPB product, issue, and sub-issue fields because no public consumer narrative was available; this is not source narrative text.'
      ELSE 'Creative text from an authorized public-ad source record; source authorization and decision scope still govern its use.'
    END text_provenance
"""

_CASE_FILTERS = """
    WHERE (? = '' OR lower(c.case_text) LIKE '%' || lower(?) || '%' OR lower(s.case_id) LIKE '%' || lower(?) || '%')
      AND (? = '' OR s.risk_category = ?)
      AND (? = '' OR s.severity = ?)
      AND (? = '' OR s.language = ?)
      AND (? = '' OR s.source = ?)
      AND (? = '' OR s.recommended_action = ?)
"""


def _case_filter_params(search: str, category: str, severity: str, language: str, source: str, action: str) -> list[object]:
    return [search, search, search, category, category, severity, severity, language, language, source, source, action, action]


def validate_feedback_decision(decision: str) -> str:
    """Return the decision if a reviewer is allowed to record it, else raise ValueError."""
    if decision not in VALID_DECISIONS:
        raise ValueError(f"Unsupported reviewer decision: {decision!r}")
    return decision


def _connect(read_only: bool = True) -> duckdb.DuckDBPyConnection:
    if not settings.db_path.exists():
        raise FileNotFoundError("Data mart is missing. Run `make ingest && make transform`.")
    return duckdb.connect(str(settings.db_path), read_only=read_only)


def _records(db: duckdb.DuckDBPyConnection, sql: str, params: list[object] | None = None) -> list[dict[str, object]]:
    cursor = db.execute(sql, params or [])
    columns = [item[0] for item in cursor.description]
    return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]


def liveness_health() -> dict[str, object]:
    return {
        "status": "alive",
        "live": True,
        "service": "adshield-api",
        "checked_at": datetime.now(UTC).isoformat(),
    }


def readiness_health() -> dict[str, object]:
    dependency_status = {name: importlib.util.find_spec(name) is not None for name in RUNTIME_DEPENDENCIES}
    result: dict[str, object] = {
        "status": "unready",
        "ready": False,
        "database_ready": False,
        "database_file": settings.db_path.name,
        "missing_tables": sorted(REQUIRED_TABLES),
        "missing_columns": {},
        "runtime_dependencies": dependency_status,
        "counts": {"cfpb_cases": 0, "score_rows": 0, "authorized_ad_rows": 0},
        "orphan_score_records": None,
        "unscored_case_records": None,
        "invalid_evidence_json_records": None,
        "invalid_cfpb_text_semantics": None,
        "snapshot_revision": None,
        "checks": {},
    }
    if not settings.db_path.exists():
        result["reason"] = "Data mart is missing"
        result["checks"] = {"database_exists": False, "runtime_dependencies": all(dependency_status.values())}
        return result

    try:
        with duckdb.connect(str(settings.db_path), read_only=True) as db:
            present = {str(row[0]) for row in db.execute("SHOW TABLES").fetchall()}
            missing_tables = sorted(REQUIRED_TABLES - present)
            missing_columns: dict[str, list[str]] = {}
            for table, expected in REQUIRED_COLUMNS.items():
                if table not in present:
                    continue
                actual = {str(row[0]) for row in db.execute(f"DESCRIBE {table}").fetchall()}
                absent = sorted(expected - actual)
                if absent:
                    missing_columns[table] = absent

            counts = {"cfpb_cases": 0, "score_rows": 0, "authorized_ad_rows": 0}
            orphan_scores = None
            unscored_cases = None
            invalid_json = None
            invalid_text_semantics = None
            revision = None
            if not missing_tables and not missing_columns:
                counts = {
                    "cfpb_cases": int(db.execute("SELECT count(*) FROM cfpb_complaints").fetchone()[0]),
                    "score_rows": int(db.execute("SELECT count(*) FROM ad_risk_scores").fetchone()[0]),
                    "authorized_ad_rows": int(db.execute("SELECT count(*) FROM ads").fetchone()[0]),
                }
                orphan_scores = int(db.execute("""
                    WITH cases AS (
                      SELECT case_id FROM cfpb_complaints
                      UNION ALL SELECT case_id FROM ads
                    )
                    SELECT count(*) FROM ad_risk_scores s
                    LEFT JOIN cases c USING (case_id)
                    WHERE c.case_id IS NULL
                """).fetchone()[0])
                unscored_cases = int(db.execute("""
                    WITH cases AS (
                      SELECT case_id FROM cfpb_complaints
                      UNION ALL SELECT case_id FROM ads
                    )
                    SELECT count(*) FROM cases c
                    LEFT JOIN ad_risk_scores s USING (case_id)
                    WHERE s.case_id IS NULL
                """).fetchone()[0])
                invalid_json = 0
                for value, in db.execute("SELECT evidence_json FROM ad_risk_scores").fetchall():
                    try:
                        parsed = json.loads(str(value or "[]"))
                        invalid_json += int(not isinstance(parsed, list))
                    except (TypeError, ValueError, json.JSONDecodeError):
                        invalid_json += 1
                invalid_text_semantics = int(db.execute("""
                    SELECT count(*) FROM cfpb_complaints
                    WHERE (has_public_narrative AND (
                             text_kind <> 'public_narrative'
                             OR trim(coalesce(public_narrative, '')) = ''
                             OR structured_summary IS NOT NULL
                           ))
                       OR (NOT has_public_narrative AND (
                             text_kind <> 'structured_summary'
                             OR trim(coalesce(structured_summary, '')) = ''
                             OR public_narrative IS NOT NULL
                           ))
                """).fetchone()[0])
                metadata = db.execute("""
                    SELECT snapshot_revision FROM deployment_metadata
                    WHERE trim(coalesce(snapshot_revision, '')) <> ''
                    ORDER BY built_at DESC LIMIT 1
                """).fetchone()
                revision = str(metadata[0]) if metadata else None

            checks = {
                "database_exists": True,
                "runtime_dependencies": all(dependency_status.values()),
                "required_tables": not missing_tables,
                "required_columns": not missing_columns,
                "cfpb_rows_present": counts["cfpb_cases"] > 0,
                "score_rows_present": counts["score_rows"] > 0,
                "no_orphan_scores": orphan_scores == 0,
                "all_cases_scored": unscored_cases == 0,
                "evidence_json_parseable": invalid_json == 0,
                "cfpb_text_semantics_valid": invalid_text_semantics == 0,
                "snapshot_revision_identifiable": bool(revision),
            }
            ready = all(checks.values())
            result.update({
                "status": "ready" if ready else "unready",
                "ready": ready,
                "database_ready": ready,
                "missing_tables": missing_tables,
                "missing_columns": missing_columns,
                "counts": counts,
                "orphan_score_records": orphan_scores,
                "unscored_case_records": unscored_cases,
                "invalid_evidence_json_records": invalid_json,
                "invalid_cfpb_text_semantics": invalid_text_semantics,
                "snapshot_revision": revision,
                "checks": checks,
                "reason": None if ready else "One or more fail-closed readiness checks did not pass",
            })
    except Exception as exc:
        result.update({
            "reason": "Data mart could not be validated",
            "error_type": type(exc).__name__,
            "checks": {"database_exists": True, "runtime_dependencies": all(dependency_status.values())},
        })
    return result


def database_health() -> dict[str, object]:
    """Backward-compatible name for the fail-closed readiness contract."""
    return readiness_health()


def overview() -> dict[str, object]:
    with _connect() as db:
        counts = db.execute("""
            SELECT (SELECT count(*) FROM cfpb_complaints),
                   (SELECT count(*) FROM cfpb_complaints WHERE has_public_narrative),
                   (SELECT count(*) FROM cfpb_complaints WHERE NOT has_public_narrative),
                   (SELECT count(*) FROM ftc_fraud_categories),
                   (SELECT count(*) FROM ads),
                   (SELECT count(*) FROM ad_risk_scores)
        """).fetchone()
        high = db.execute("SELECT count(*) FROM ad_risk_scores WHERE risk_score >= 0.65").fetchone()[0]
        review = db.execute("SELECT count(*) FROM ad_risk_scores WHERE needs_human_review").fetchone()[0]
        auto_cases = db.execute("SELECT count(*) FROM ad_risk_scores WHERE NOT needs_human_review AND source = 'Meta'").fetchone()[0]
        latest = db.execute("SELECT max(evaluated_at) FROM ad_risk_scores").fetchone()[0]
        retrieval = db.execute("SELECT retrieval_path FROM cfpb_complaints LIMIT 1").fetchone()
        cfpb_retrieved_at = db.execute("SELECT max(retrieved_at) FROM cfpb_complaints").fetchone()[0]
    cfpb_count, cfpb_public_narratives, cfpb_structured_summaries, ftc_count, ads_count, scored = map(int, counts)
    return {
        # Case-level and aggregate records are counted separately and never summed.
        # The 83 FTC rows are aggregate breakdowns (each row summarizes many thousands of
        # consumer reports), so adding them to individual CFPB narratives would produce a
        # mixed-granularity total that describes neither population.
        "case_level_records": cfpb_count + ads_count,
        "cfpb_derived_cases": cfpb_count,
        "cfpb_public_narrative_cases": cfpb_public_narratives,
        "cfpb_structured_summary_cases": cfpb_structured_summaries,
        "aggregate_reference_rows": ftc_count,
        "cases_analyzed": scored,
        "high_risk_cases": int(high),
        "high_risk_rate": round(high / scored, 3) if scored else 0,
        "review_queue_size": int(review),
        "estimated_minutes_saved": int(auto_cases) * 3,
        "last_updated": str(latest) if latest else None,
        "cfpb_retrieved_at": str(cfpb_retrieved_at) if cfpb_retrieved_at else None,
        "sources": [
            {"key": "ftc", "name": "FTC Consumer Sentinel", "records": ftc_count, "status": "loaded", "detail": "Official 2024 aggregate archive · category and state breakdowns, not case records"},
            {
                "key": "cfpb", "name": "CFPB Complaints", "records": cfpb_count, "status": "loaded",
                "detail": (retrieval[0] if retrieval else "unknown").replace("_", " "),
                "public_narrative_records": cfpb_public_narratives,
                "structured_summary_records": cfpb_structured_summaries,
            },
            {"key": "meta", "name": "Meta Ad Library", "records": ads_count, "status": "loaded" if ads_count else "optional", "detail": "Official API token required"},
        ],
    }


def cases(search: str = "", category: str = "", severity: str = "", language: str = "", source: str = "", action: str = "", limit: int = 200, offset: int = 0) -> list[dict[str, object]]:
    sql = _CASE_TEXTS + """
        SELECT
    """ + _CASE_PROJECTION + """
        FROM ad_risk_scores s JOIN case_texts c USING (case_id)
    """ + _CASE_FILTERS + " ORDER BY s.risk_score DESC, s.case_date DESC NULLS LAST LIMIT ? OFFSET ?"
    params = [*_case_filter_params(search, category, severity, language, source, action), limit, offset]
    with _connect() as db:
        return _records(db, sql, params)


def case_count(search: str = "", category: str = "", severity: str = "", language: str = "", source: str = "", action: str = "") -> int:
    sql = _CASE_TEXTS + """
        SELECT count(*)
        FROM ad_risk_scores s JOIN case_texts c USING (case_id)
    """ + _CASE_FILTERS
    with _connect() as db:
        return int(db.execute(sql, _case_filter_params(search, category, severity, language, source, action)).fetchone()[0])


_SINGLE_CASE_SQL = _CASE_TEXTS + """
    SELECT
""" + _CASE_PROJECTION + """
    FROM ad_risk_scores s JOIN case_texts c USING (case_id)
    WHERE s.case_id = ?
"""


def case_detail(case_id: str) -> dict[str, object] | None:
    with _connect() as db:
        base_rows = _records(db, _SINGLE_CASE_SQL, [case_id])
    if not base_rows:
        return None
    base = base_rows[0]
    with _connect() as db:
        score = _records(db, "SELECT * FROM ad_risk_scores WHERE case_id = ?", [case_id])[0]
        rule_ids = json.loads(score.get("matched_policy_rule_ids_json") or "[]")
        policies = _records(db, "SELECT * FROM policy_rules WHERE rule_id IN (SELECT unnest(?::VARCHAR[]))", [rule_ids]) if rule_ids else []
        governance = review_snapshot(db, case_id)
    score["evidence"] = json.loads(score.pop("evidence_json") or "[]")
    score["matched_policy_rule_ids"] = rule_ids
    policy_selection = {
        "status": score.get("policy_selection_status") or ("category_specific_match" if policies else "no_category_specific_match"),
        "requested_category": score.get("risk_category"),
        "matched_rule_ids": rule_ids,
        "explanation": score.get("policy_selection_explanation") or (
            f"Selected {len(policies)} category-specific public policy reference(s)."
            if policies else
            "No category-specific policy reference selected. General guidance, if shown, is labelled non-category-specific."
        ),
    }
    general_guidance = []
    if not policies:
        general_guidance = [
            {
                **rule.__dict__,
                "selection_scope": "general_non_category_specific",
                "label": "General policy guidance — not category-specific",
            }
            for rule in general_policy_guidance()
        ]
    detail = {
        **base,
        **score,
        "policies": policies,
        "policy_selection": policy_selection,
        "general_policy_guidance": general_guidance,
        "review_governance": {
            **governance,
            "metrics_eligible": bool(
                governance["governance_approved"]
                and governance["decision"] in METRIC_LABEL_DECISIONS
                and str(score.get("source") or "").upper() == "META"
                and score.get("decision_scope") == "ad_triage"
            ),
        },
    }
    detail["decision_trace"] = decision_trace(detail, CURRENT_STRATEGY)
    detail["shadow_evaluation"] = {
        "label": "Candidate shadow result — does not replace the authoritative deterministic decision.",
        "authoritative_action": detail["recommended_action"],
        "candidate": decision_trace(detail, CANDIDATE_STRATEGY),
    }
    return detail


def _allowed_decisions(source: object, decision_scope: object) -> set[str]:
    return (
        {"relevant prior", "not relevant", "needs specialist review", "wrong category"}
        if str(source).upper() == "CFPB" or decision_scope == "risk_prior"
        else {"approve", "reject", "escalate", "wrong category", "false positive", "false negative"}
    )


def save_feedback(case_id: str, decision: str, notes: str = "", *, reviewer_id: str, reviewer_role: str = "reviewer") -> dict[str, object]:
    if not getattr(settings, "feedback_writable", True):
        raise PermissionError(
            "The public Vercel demo is a read-only evidence snapshot. "
            "Run the project locally to persist reviewer feedback."
        )
    actor = Actor(reviewer_id, reviewer_role)
    require_permission(actor, "review.submit")
    with _connect(read_only=False) as db:
        ensure_review_tables(db)
        record = db.execute("SELECT source, decision_scope FROM ad_risk_scores WHERE case_id = ?", [case_id]).fetchone()
        if not record:
            raise LookupError(f"Unknown case_id: {case_id}")
        validate_feedback_decision(decision)
        source, decision_scope = record
        allowed = _allowed_decisions(source, decision_scope)
        if decision not in allowed:
            raise ValueError(f"Decision {decision!r} is not permitted for {decision_scope} scope")
        state = str(review_snapshot(db, case_id)["state"])
        if state not in {UNREVIEWED, REVIEWER_1_COMPLETE}:
            raise ValueError(f"Case review state is {state}; no additional independent review may be submitted")
        if reviewer_has_submitted(db, case_id, actor.actor_id):
            raise ValueError("A reviewer may submit only one independent review per case")
        payload = {"feedback_id": str(uuid.uuid4()), "case_id": case_id, "reviewer_decision": decision, "notes": notes, "created_at": datetime.now(UTC).isoformat()}
        db.execute("BEGIN TRANSACTION")
        try:
            db.execute("""
                INSERT INTO human_review_feedback
                  (feedback_id, case_id, reviewer_decision, notes, created_at)
                VALUES (?, ?, ?, ?, ?)
            """, list(payload.values()))
            db.execute("""
                INSERT INTO reviewer_identity_audit
                  (feedback_id, reviewer_id, reviewer_role, recorded_at)
                VALUES (?, ?, ?, ?)
            """, [payload["feedback_id"], actor.actor_id, actor.role, payload["created_at"]])
            updated = review_snapshot(db, case_id)
            db.execute("COMMIT")
        except Exception:
            db.execute("ROLLBACK")
            raise
    return {
        "case_id": case_id,
        "reviewer_decision": decision,
        "created_at": payload["created_at"],
        "review_governance": updated,
    }


def adjudicate_feedback(
    case_id: str,
    decision: str,
    notes: str = "",
    *,
    adjudicator_id: str,
    adjudicator_role: str = "senior_reviewer",
) -> dict[str, object]:
    if not getattr(settings, "feedback_writable", True):
        raise PermissionError("The public Vercel demo is read-only; adjudication is available only in a governed local deployment.")
    actor = Actor(adjudicator_id, adjudicator_role)
    require_permission(actor, "review.adjudicate")
    with _connect(read_only=False) as db:
        ensure_review_tables(db)
        record = db.execute("SELECT source, decision_scope FROM ad_risk_scores WHERE case_id = ?", [case_id]).fetchone()
        if not record:
            raise LookupError(f"Unknown case_id: {case_id}")
        validate_feedback_decision(decision)
        source, decision_scope = record
        if decision not in _allowed_decisions(source, decision_scope):
            raise ValueError(f"Decision {decision!r} is not permitted for {decision_scope} scope")
        snapshot = review_snapshot(db, case_id)
        if snapshot["state"] != ADJUDICATION_REQUIRED:
            raise ValueError("Adjudication is allowed only after two distinct reviewers disagree")
        if actor.actor_id in reviewer_ids(db, case_id):
            raise ValueError("The adjudicator must be distinct from both independent reviewers")
        existing = int(db.execute("SELECT count(*) FROM review_adjudications WHERE case_id = ?", [case_id]).fetchone()[0])
        if existing:
            raise ValueError("This case has already been adjudicated")
        created_at = datetime.now(UTC).isoformat()
        db.execute("""
            INSERT INTO review_adjudications
              (adjudication_id, case_id, adjudicated_decision, notes, adjudicator_id, adjudicator_role, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, [str(uuid.uuid4()), case_id, decision, notes, actor.actor_id, actor.role, created_at])
        updated = review_snapshot(db, case_id)
    return {
        "case_id": case_id,
        "adjudicated_decision": decision,
        "created_at": created_at,
        "review_governance": updated,
    }


def metrics() -> dict[str, object]:
    return {**metric_diagnosis(), "evaluation": evaluation_metrics()}


def policies() -> list[dict[str, object]]:
    with _connect() as db:
        return _records(db, "SELECT * FROM policy_rules ORDER BY category, rule_id")


def llm_comparison(limit: int = 5, run_llm: bool = False) -> dict[str, object]:
    """Deterministic rule output vs. optional LLM output for a small sample of scored cases.

    The deterministic engine is always the default. A paid LLM call requires explicit server
    enablement, a provider key, a non-public local environment, and an operator-triggered request;
    otherwise the LLM column is an explicit empty state.
    """
    return rule_vs_llm_comparison(limit=limit, run_llm=run_llm)


def mandarin_lab() -> dict[str, object]:
    terms = [{"term": term, "pinyin": values[0], "gloss": values[1], "category": values[2]} for term, values in MANDARIN_TERMS.items()]
    examples = []
    for row in cases(limit=10000):
        matches = [term for term in MANDARIN_TERMS if term in (row.get("case_text") or "")]
        if matches:
            examples.append({"case_id": row["case_id"], "source": row["source"], "matches": matches, "excerpt": row["case_text"][:240]})
    return {
        "terms": terms,
        "real_record_examples": examples[:20],
        "tested_coverage": [
            {"capability": "literal", "status": "tested", "scope": f"{len(terms)} curated canonical terms"},
            {"capability": "normalized pinyin", "status": "tested", "scope": "canonical terms with explicit pinyin mappings"},
            {"capability": "split character", "status": "tested", "scope": "short punctuation or whitespace splits"},
            {"capability": "curated homophones", "status": "tested", "scope": f"{len(CURATED_HOMOPHONE_VARIANTS)} explicit variants"},
            {"capability": "OCR / ASR text", "status": "adapter ready", "scope": "provenance-tagged caller-supplied text; upstream identity is not authenticated; no raw-media claim"},
            {"capability": "novel homophones / cultural code words", "status": "human review", "scope": "not auto-promoted"},
        ],
        "curated_homophone_variants": [{"variant": variant, "canonical_term": values[0], "category": values[1]} for variant, values in CURATED_HOMOPHONE_VARIANTS.items()],
        "note": "Candidate v2.1 adds four tested, explicit homophone substitutions and provenance-preserving OCR/ASR text inputs. Novel variants and raw media still require bilingual or multimodal review.",
    }


def policy_studio() -> dict[str, object]:
    return {
        "data_scope": "hypothetical_simulation",
        "truth_boundary": "Original public-demo configuration informed by general governance patterns; not internal platform policy.",
        "taxonomy": RISK_TAXONOMY,
        "signals": RISK_SIGNALS,
        "exceptions": RISK_EXCEPTIONS,
        "policy_packs": POLICY_PACKS,
    }


def strategy_catalog() -> dict[str, object]:
    return {
        "authoritative_engine": "deterministic_rules_v1",
        "active_version": CURRENT_STRATEGY.to_dict(),
        "candidate_version": CANDIDATE_STRATEGY.to_dict(),
        "versions": [item.to_dict() for item in STRATEGIES],
        "lifecycle_states": ["draft", "shadow", "enforced", "paused", "retired"],
        "actions": ["allow", "hold", "escalate", "soft reject", "hard reject"],
        "guardrail": "Unvalidated candidate strategies can run only in simulation or shadow mode.",
    }


def benchmark_lab(include_results: bool = False) -> dict[str, object]:
    baseline = run_benchmark(CURRENT_STRATEGY)
    result = run_benchmark(CANDIDATE_STRATEGY)
    result["baseline"] = {key: baseline[key] for key in ("strategy_version", "category_agreement", "evidence_coverage", "routing_agreement", "false_positive_scenario_agreement", "promotion_gate")}
    result["comparison_note"] = f"Candidate v2.1 was remediated against these same frozen {result['scenario_count']} scenarios, so its agreement is development-set regression coverage rather than generalization. Passing this curated gate does not authorize production promotion."
    if not include_results:
        result.pop("results", None)
    return result


def multimodal_text_evaluation(creative_text: str, ocr_text: str | None = None, asr_text: str | None = None) -> dict[str, object]:
    return extract_multimodal_text_evidence(creative_text, ocr_text=ocr_text, asr_text=asr_text)


def holdout_benchmark() -> dict[str, object]:
    """Same-author surface-form transfer check authored after v2.1 was frozen.

    The curated scenarios are the development set v2.1 was tuned against; this set was
    not, so it checks transfer outside the tuning manifest rather than regression coverage.
    It is not independent evidence about unseen or production ads.
    """
    dev_v1 = run_benchmark(CURRENT_STRATEGY)
    dev_v21 = run_benchmark(CANDIDATE_STRATEGY)
    hold_v1 = run_benchmark(CURRENT_STRATEGY, cases=HOLDOUT_BENCHMARK_CASES)
    hold_v21 = run_benchmark(CANDIDATE_STRATEGY, cases=HOLDOUT_BENCHMARK_CASES)

    def summarize(result: dict[str, object]) -> dict[str, object]:
        return {
            "scenario_count": result["scenario_count"],
            "category_agreement": result["category_agreement"],
            "routing_agreement": result["routing_agreement"],
        }

    misses = [
        {
            "scenario_id": row["scenario_id"],
            "expected_category": row["expected_category"],
            "observed_category": row["evaluation"]["category"],
            "expected_routing": row["expected_routing"],
            "observed_routing": row["evaluation"]["recommended_action"],
            "category_agreement": row["category_agreement"],
            "routing_agreement": row["routing_agreement"],
        }
        for row in hold_v21["results"]
        if not row["category_agreement"] or not row["routing_agreement"]
    ]
    return {
        "data_scope": "curated_holdout_benchmark",
        "label": "Same-author held-out scenarios authored after v2.1 was frozen; checks transfer across these surface forms only, not external generalization.",
        "development_set": {"v1": summarize(dev_v1), "candidate_v2_1": summarize(dev_v21)},
        "holdout_set": {"v1": summarize(hold_v1), "candidate_v2_1": summarize(hold_v21)},
        "generalization_gap": {
            "category_agreement": round(float(dev_v21["category_agreement"]) - float(hold_v21["category_agreement"]), 3),
            "routing_agreement": round(float(dev_v21["routing_agreement"]) - float(hold_v21["routing_agreement"]), 3),
        },
        "readout": (
            "Candidate v2.1 beats v1 within these same-author held-out scenarios, but agreement drops "
            "sharply from the development set. The gap is the honest cost of tuning rules against a fixed "
            "label set: most held-out misses are phrasings, slang, and non-keyword synonyms the deterministic "
            "matcher has no term for. This is not evidence of performance on unseen or production ads."
        ),
        "holdout_misses": misses,
    }


def launch_readiness() -> dict[str, object]:
    candidate = run_benchmark(CANDIDATE_STRATEGY)
    heldout_candidate = run_benchmark(CANDIDATE_STRATEGY, cases=HOLDOUT_BENCHMARK_CASES)
    with _connect() as db:
        authorized_ads = int(db.execute("SELECT count(*) FROM ads").fetchone()[0])
        feedback_count = int(db.execute("SELECT count(*) FROM human_review_feedback").fetchone()[0])
        tables = {str(item[0]) for item in db.execute("SHOW TABLES").fetchall()}
        identity_count = int(db.execute("SELECT count(*) FROM reviewer_identity_audit").fetchone()[0]) if "reviewer_identity_audit" in tables else 0
    # Existing feedback is single-reviewer product feedback. It is deliberately not
    # reclassified as independent ground truth.
    evidence = PromotionEvidence(
        candidate_version=CANDIDATE_STRATEGY.version_id,
        rollback_target=CURRENT_STRATEGY.version_id,
        category_agreement=float(candidate["category_agreement"]),
        routing_agreement=float(candidate["routing_agreement"]),
        exception_routing_agreement=float(candidate["false_positive_scenario_agreement"]),
        authorized_ad_records=authorized_ads,
        independently_labeled_ads=0,
        independent_label_agreement=None,
        reviewer_identity_coverage=round(identity_count / feedback_count, 3) if feedback_count else None,
        sla_compliance=None,
        policy_owner_approved=False,
        heldout_category_agreement=float(heldout_candidate["category_agreement"]),
        heldout_routing_agreement=float(heldout_candidate["routing_agreement"]),
    )
    readiness = promotion_readiness(evidence)
    public_evidence = public_evidence_registry()
    return {
        **readiness,
        "benchmark_gate": candidate["promotion_gate"],
        "heldout_gate": {
            "scenario_count": heldout_candidate["scenario_count"],
            "category_agreement": heldout_candidate["category_agreement"],
            "routing_agreement": heldout_candidate["routing_agreement"],
            "status": "pass"
            if float(heldout_candidate["category_agreement"]) >= 0.90
            and float(heldout_candidate["routing_agreement"]) >= 0.90
            else "hold",
        },
        "observed_feedback_records": feedback_count,
        "rbac": {"implemented_roles": ["reviewer", "senior_reviewer", "queue_manager", "policy_owner", "release_manager", "auditor"], "default": "deny", "public_demo_mutations": "disabled"},
        "independent_labeling": {"minimum_reviewers": 2, "blind_until_minimum_labels": True, "disagreements_require_adjudication": True},
        "sla_monitoring": {"implemented": True, "status": "awaiting persisted review assignments"},
        "promotion_service": {"implemented": True, "automatic_promotion": False, "required_role": "release_manager", "rollback_target": CURRENT_STRATEGY.version_id, "audit_log": "append-only adapter contract"},
        "data_access": {"authorized_batch_validator": True, "persisted_authorized_ads": authorized_ads, "truth_boundary": "No authorized internal ads, enforcement labels, or advertiser history are present in this snapshot."},
        "public_evidence": {
            "source_ads_represented_in_aggregates": public_evidence["sources"][0]["records"],
            "row_level_ad_records": 0,
            "evidence_scope": "derived_aggregate_only",
            "independent_annotators": public_evidence["sources"][0]["independent_annotators"],
            "label_scope": public_evidence["sources"][0]["label_scope"],
            "promotion_eligible": False,
            "why": (
                "Derived participant-perception aggregates add descriptive context, but no row-level ads or "
                "source media are loaded and the evidence cannot replace platform enforcement ground truth."
            ),
        },
    }


def public_evidence() -> dict[str, object]:
    return public_evidence_registry()


def evaluate_strategies(assumptions: dict[str, float] | None = None) -> dict[str, object]:
    return strategy_evaluation(assumptions)


def preview_strategy(risk_threshold: float, escalation_threshold: float, reviewer_capacity: int) -> dict[str, object]:
    return preview_candidate_strategy(risk_threshold, escalation_threshold, reviewer_capacity)


def advertiser_integrity() -> dict[str, object]:
    with _connect() as db:
        real_profiles = _records(db, """
            SELECT a.advertiser_id, max(a.advertiser_name) display_name,
                   'authorized_public_ads' data_scope, count(*) total_creatives,
                   count(*) FILTER (WHERE s.needs_human_review) reviewed_creatives,
                   count(*) FILTER (WHERE s.recommended_action IN ('soft reject', 'hard reject')) rejected_creatives,
                   round(avg(CASE WHEN s.needs_human_review THEN 1.0 ELSE 0.0 END), 3) escalation_rate,
                   list(DISTINCT s.risk_category) repeated_risk_categories,
                   CASE WHEN max(s.risk_score) >= 0.85 THEN 'high' WHEN max(s.risk_score) >= 0.4 THEN 'medium' ELSE 'low' END integrity_risk_level
            FROM ads a JOIN ad_risk_scores s ON a.case_id = s.case_id
            GROUP BY a.advertiser_id
            ORDER BY max(s.risk_score) DESC
        """)
    for row in real_profiles:
        row.update({"recommended_analyst_action": "Inspect public creative-level evidence; no linked-entity relationship is inferred.", "associated_landing_pages": [], "off_platform_contact_signals": None, "similar_creative_clusters": None, "velocity_signals": None, "prior_reviewer_decisions": [], "appeal_or_reversal_status": "not available"})
    return {
        "real_public_profiles": real_profiles,
        "curated_benchmark_profiles": curated_advertiser_profiles(),
        "truth_boundary": "Curated advertisers are hypothetical benchmark entities. They are never mixed with real public ad profiles.",
        "layers": ["content-level", "campaign-level", "advertiser-level", "network-level (unavailable without authorized linkage data)"],
    }


def emerging_risks() -> dict[str, object]:
    with _connect() as db:
        rows = _records(db, """
            WITH evidence AS (
              SELECT case_date, language, source, risk_category,
                     json_extract_string(item.value, '$.term') term
              FROM ad_risk_scores, json_each(evidence_json) item
              WHERE case_date IS NOT NULL
            ), bounds AS (SELECT max(case_date) latest FROM evidence),
            counts AS (
              SELECT term, language, risk_category,
                     count(*) FILTER (WHERE case_date >= latest - INTERVAL 90 DAY) recent_count,
                     count(*) FILTER (WHERE case_date >= latest - INTERVAL 180 DAY AND case_date < latest - INTERVAL 90 DAY) baseline_count,
                     max(case_date) latest_seen
              FROM evidence, bounds WHERE term IS NOT NULL AND term <> ''
              GROUP BY term, language, risk_category
            )
            SELECT term emerging_signal, language, risk_category affected_category,
                   recent_count, baseline_count,
                   round((recent_count + 1.0) / (baseline_count + 1.0), 2) growth_ratio,
                   latest_seen
            FROM counts WHERE recent_count > baseline_count
            ORDER BY growth_ratio DESC, recent_count DESC LIMIT 20
        """)
        text_rows = _records(db, """
            WITH texts AS (
              SELECT s.case_date, s.source, s.risk_category, s.language, s.evidence_json, c.case_text
              FROM ad_risk_scores s JOIN cfpb_complaints c USING (case_id)
              WHERE s.case_date IS NOT NULL
            ), bounds AS (SELECT max(case_date) latest FROM texts)
            SELECT case_text, source, risk_category, language, evidence_json,
                   CASE WHEN case_date >= latest - INTERVAL 90 DAY THEN 'recent_90d' ELSE 'prior_90d' END period
              FROM texts, bounds WHERE case_date >= latest - INTERVAL 180 DAY
        """)
        mix = _records(db, """
            WITH bounds AS (SELECT max(case_date) latest FROM ad_risk_scores WHERE case_date IS NOT NULL)
            SELECT source, risk_category,
                   CASE WHEN case_date >= latest - INTERVAL 90 DAY THEN 'recent_90d' ELSE 'prior_90d' END period,
                   count(*) cases
            FROM ad_risk_scores, bounds WHERE case_date >= latest - INTERVAL 180 DAY
            GROUP BY source, risk_category, period ORDER BY period, cases DESC
        """)
        category_spikes = _records(db, """
            WITH bounds AS (SELECT max(case_date) latest FROM ad_risk_scores WHERE case_date IS NOT NULL), counts AS (
              SELECT risk_category,
                     count(*) FILTER (WHERE case_date >= latest - INTERVAL 90 DAY) recent_count,
                     count(*) FILTER (WHERE case_date >= latest - INTERVAL 180 DAY AND case_date < latest - INTERVAL 90 DAY) baseline_count
              FROM ad_risk_scores, bounds WHERE case_date IS NOT NULL GROUP BY risk_category
            )
            SELECT *, round((recent_count + 1.0) / (baseline_count + 1.0), 2) growth_ratio
            FROM counts ORDER BY growth_ratio DESC, recent_count DESC
        """)
    for row in rows:
        sample = next((str(item["case_text"])[:220] for item in text_rows if str(row["emerging_signal"]).lower() in str(item["case_text"]).lower()), None)
        row.update({"sample_evidence": sample, "evidence_strength": "descriptive" if row["recent_count"] < 5 else "moderate descriptive", "analyst_next_step": "investigate", "status": "candidate_only"})
    token_counts = {"recent_90d": Counter(), "prior_90d": Counter()}
    for item in text_rows:
        tokens = re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]{2,4}", str(item["case_text"]).lower())
        ngrams = tokens + [f"{left} {right}" for left, right in zip(tokens, tokens[1:])]
        token_counts[str(item["period"])].update(ngrams)
    novel_ngrams = []
    for term, recent_count in token_counts["recent_90d"].most_common(100):
        baseline_count = token_counts["prior_90d"].get(term, 0)
        if recent_count >= 1 and recent_count > baseline_count:
            novel_ngrams.append({"term": term, "recent_count": recent_count, "baseline_count": baseline_count, "growth_ratio": round((recent_count + 1) / (baseline_count + 1), 2), "status": "candidate_only"})
        if len(novel_ngrams) == 20:
            break
    pair_counts = {"recent_90d": Counter(), "prior_90d": Counter()}
    for item in text_rows:
        terms = sorted({str(evidence.get("term") or "") for evidence in json.loads(str(item.get("evidence_json") or "[]")) if evidence.get("term")})
        pair_counts[str(item["period"])].update(" + ".join(pair) for pair in combinations(terms, 2))
    unusual_combinations = [{"evidence_combination": term, "recent_count": count, "baseline_count": pair_counts["prior_90d"].get(term, 0), "status": "candidate_only"} for term, count in pair_counts["recent_90d"].most_common(15) if count > pair_counts["prior_90d"].get(term, 0)]
    return {"data_scope": "real_public", "method": "Recent 90-day evidence and unigram/bigram counts versus the immediately preceding 90-day window, with additive smoothing.", "causality_note": "Descriptive prioritization only; discovered terms are never added to active policy automatically.", "candidates": rows, "novel_ngrams": novel_ngrams, "category_spikes": category_spikes, "unusual_evidence_combinations": unusual_combinations, "source_category_mix": mix}


def operational_performance(sample_size: int = 40) -> dict[str, object]:
    sample = cases(limit=min(sample_size, 100))
    measurements: dict[str, list[float]] = {"evidence_extraction": [], "policy_retrieval": [], "end_to_end_scoring_call": [], "total_pipeline": []}
    failures = 0
    for row in sample:
        pipeline_started = time.perf_counter()
        try:
            text = str(row.get("case_text") or "")
            started = time.perf_counter()
            extract_evidence(text)
            measurements["evidence_extraction"].append((time.perf_counter() - started) * 1000)
            started = time.perf_counter()
            retrieve_policy_rules(str(row.get("risk_category") or ""))
            measurements["policy_retrieval"].append((time.perf_counter() - started) * 1000)
            started = time.perf_counter()
            score_case(str(row["case_id"]), text, str(row.get("product") or ""), str(row["source"]))
            measurements["end_to_end_scoring_call"].append((time.perf_counter() - started) * 1000)
        except Exception:
            failures += 1
        measurements["total_pipeline"].append((time.perf_counter() - pipeline_started) * 1000)
    def percentile(values: list[float], quantile: float) -> float:
        ordered = sorted(values)
        if not ordered:
            return 0.0
        index = min(len(ordered) - 1, max(0, math.ceil(quantile * len(ordered)) - 1))
        return round(ordered[index], 3)
    stages = {name: {"p50_latency_ms": percentile(values, 0.5), "p95_latency_ms": percentile(values, 0.95), "p99_latency_ms": percentile(values, 0.99), "measurement_count": len(values)} for name, values in measurements.items()}
    total_ms = sum(measurements["total_pipeline"])
    total = stages["total_pipeline"]
    return {"measurement_scope": "local_request_benchmark", "traffic_claim": "Measured on this request; not production-scale traffic.", "request_count": len(sample), **{key: total[key] for key in ("p50_latency_ms", "p95_latency_ms", "p99_latency_ms")}, "stages": stages, "stage_notes": {"evidence_extraction": "Isolated evidence-extraction call.", "policy_retrieval": "Isolated policy-retrieval call.", "end_to_end_scoring_call": "Complete deterministic score_case call, including its own extraction and policy lookup.", "total_pipeline": "Measurement harness total: isolated checks plus the complete scoring call."}, "timeout_count": 0, "failure_count": failures, "throughput_cases_per_second": round(len(sample) / max(total_ms / 1000, 0.001), 2), "estimated_cost_per_reviewed_case": 0.0, "cost_note": "Deterministic local execution; optional paid LLM cost is excluded unless explicitly run."}


def system_provenance() -> dict[str, object]:
    return {
        "data_scopes": {
            "real_public": (
                "FTC aggregate records and scrubbed CFPB complaint records used for research priors."
            ),
            "external_independent_validation": (
                "UW real-web-ad perception aggregates under an analyst-authored category mapping; "
                "informative only and never enforcement ground truth."
            ),
            "authorized_public_ads": (
                "Meta creatives may enter the product mart after authorized retrieval. TikTok raw-page "
                "connector output is not yet normalized into product evidence."
            ),
            "curated_benchmark": (
                "Hypothetical labeled evaluation scenarios, isolated from real-data KPIs."
            ),
            "hypothetical_simulation": (
                "Editable strategy and business assumptions, never observed values."
            ),
            "test_fixture": "Automated-test records only.",
        },
        "controls": [
            "CFPB actions are restricted to research-prior routing",
            "External opinion labels cannot satisfy internal enforcement-label gates",
            "Benchmark rows are not queried by real-public KPI endpoints",
            "Candidate strategy results are stored and displayed separately",
            "Precision, recall, and F1 remain empty without eligible reviewer labels",
            (
                "Optional model calls require explicit server enablement, a configured provider key, "
                "an operator-triggered local request, and are disabled in public-demo mode"
            ),
            "Optional model batches are capped, rate-budgeted in process, and time-bounded",
        ],
        "deployment_mode": "public_read_only_snapshot" if settings.public_demo else "local_writable_mart",
    }
