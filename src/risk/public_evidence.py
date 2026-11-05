from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from src.config import settings


def _read_json(path: Path) -> dict[str, object] | None:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _probe_time(value: object) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed.astimezone(UTC) if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _availability_summary(payload: dict[str, object] | None) -> dict[str, object]:
    raw = payload.get("observations", []) if payload else []
    observations = []
    for item in raw if isinstance(raw, list) else []:
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("passed"), bool)
            or item.get("measurement_valid") is False
        ):
            continue
        checked_at = _probe_time(item.get("checked_at"))
        if checked_at is not None:
            observations.append((checked_at, item))
    observations.sort(key=lambda item: item[0])
    count = len(observations)
    passed = sum(bool(item[1]["passed"]) for item in observations)
    first = observations[0] if observations else None
    latest = observations[-1] if observations else None
    successes = [item for item in observations if bool(item[1]["passed"])]
    last_success = successes[-1] if successes else None
    # Match the monitor's eligibility rule exactly: this is elapsed duration, not inclusive
    # calendar dates. Daily observations from day 0 through day 27 span only 27 elapsed days.
    window_days = round((latest[0] - first[0]).total_seconds() / 86400, 2) if first and latest else 0.0
    sample_sufficient = count >= 28 and window_days >= 28
    return {
        "status": "reporting_eligible" if sample_sufficient else "insufficient_monitoring_history" if count else "awaiting_first_probe",
        "status_label": "Observed reachability available" if sample_sufficient else "Insufficient monitoring history" if count else "Awaiting first probe",
        "observation_count": count,
        "raw_observation_count": len(raw) if isinstance(raw, list) else 0,
        "valid_observation_count": count,
        "measurement_error_count": (len(raw) if isinstance(raw, list) else 0) - count,
        "passed_observations": passed,
        "observation_window": {
            "start": first[1].get("checked_at") if first else None,
            "end": latest[1].get("checked_at") if latest else None,
            "days": window_days,
        },
        "last_successful_probe": last_success[1] if last_success else None,
        "latest_probe": latest[1] if latest else None,
        "latest_probe_result": "passed" if latest and latest[1]["passed"] else "failed" if latest else "unavailable",
        "sample_sufficient": sample_sufficient,
        "observed_reachability": round(passed / count, 4) if sample_sufficient else None,
        # Backwards-compatible alias; still withheld until both count and window gates pass.
        "observed_availability": round(passed / count, 4) if sample_sufficient else None,
        "minimum_observations_for_reporting": 28,
        "minimum_window_days_for_reporting": 28,
        "reporting_eligible": sample_sufficient,
        "history_source": "release_frozen_tracked_snapshot",
        "cumulative_history_location": "GitHub Actions run artifacts",
        "snapshot_as_of": latest[1].get("checked_at") if latest else None,
        "live_sync": False,
        "claim_boundary": (
            "External API reachability only; not reviewer decision SLA and not an SLA commitment. "
            "The app reads a release-frozen tracked snapshot, not live monitoring state; cumulative "
            "per-run history is retained in GitHub Actions artifacts."
        ),
    }


def public_evidence_registry() -> dict[str, object]:
    root = settings.root / "data" / "public_validation"
    uw = _read_json(root / "uw_bad_ads_summary.json")
    availability = _read_json(root / "production_availability.json")
    availability_summary = _availability_summary(availability)
    return {
        "data_scope": "public_evidence_registry",
        "sources": [
            {
                "key": "uw_ad_perceptions",
                "name": "UW CHI 2021 Ad Perceptions",
                "status": "aggregate_evidence_loaded" if uw else "not_loaded",
                "records": uw.get("ad_records", 0) if uw else 0,
                "independent_annotators": uw.get("reported_unique_annotators", 0) if uw else 0,
                "label_scope": "participant opinions",
                "promotion_eligible": False,
                "source_url": uw.get("source_page") if uw else "https://badads.cs.washington.edu/datasets.html",
                "truth_boundary": uw.get("truth_boundary") if uw else "Not loaded.",
            },
            {
                "key": "tiktok_commercial_content",
                "name": "TikTok Commercial Content API",
                "status": "raw_connector_token_configured" if settings.tiktok_research_access_token else "approval_required",
                "records": 0,
                "label_scope": "public ad and advertiser metadata; status is not an internal violation label",
                "promotion_eligible": False,
                "source_url": "https://developers.tiktok.com/products/commercial-content-api/",
                "truth_boundary": (
                    "Approval-gated raw-page retrieval is implemented. TikTok pages are not yet normalized into "
                    "the product mart, so the product claims zero TikTok records even when a token is configured."
                ),
            },
        ],
        "uw_summary": uw,
        "identity_provider": {
            "status": "not_configured",
            "public_substitute_available": False,
            "required_control": "Organization-owned OIDC provider with cryptographically verified identities and role claims.",
            "reason": "Public identities cannot establish who performed a production review; using them would weaken the audit trail.",
        },
        "availability_monitoring": availability_summary,
        "answer": {
            "real_public_ads": "aggregate evidence only; no row-level ads loaded",
            "independent_public_labels": "available as opinion/research labels, not enforcement truth",
            "formal_identity": "must be deployment-owned; no safe public substitute",
            "production_sla": "must be observed from this deployment; public monitor now records reachability only",
        },
    }
