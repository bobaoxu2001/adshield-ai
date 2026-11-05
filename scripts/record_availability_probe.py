from __future__ import annotations

import argparse
import json
import ssl
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import certifi

MIN_REPORTING_OBSERVATIONS = 28
MIN_REPORTING_WINDOW_DAYS = 28
SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())


def _get(url: str) -> dict[str, object]:
    started = time.perf_counter()
    request = Request(url, headers={"User-Agent": "AdShieldAI-Public-Monitor/1.0"})
    try:
        with urlopen(request, timeout=30, context=SSL_CONTEXT) as response:
            payload = json.loads(response.read().decode("utf-8"))
            status = response.status
        error = None
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        payload = None
        status = getattr(exc, "code", None)
        error = f"{type(exc).__name__}: {exc}"
    return {
        "url": url,
        "http_status": status,
        "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        "json": payload,
        "error": error,
    }


def _parse_checked_at(value: object) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo is not None else None
    except ValueError:
        return None


def summarize_history(observations: list[dict[str, object]]) -> dict[str, object]:
    valid = [
        item
        for item in observations
        if _parse_checked_at(item.get("checked_at")) is not None
        and isinstance(item.get("passed"), bool)
        and item.get("measurement_valid") is not False
    ]
    valid.sort(key=lambda item: _parse_checked_at(item.get("checked_at")) or datetime.min.replace(tzinfo=UTC))
    first = _parse_checked_at(valid[0]["checked_at"]) if valid else None
    last = _parse_checked_at(valid[-1]["checked_at"]) if valid else None
    window_days = round((last - first).total_seconds() / 86400, 2) if first and last else 0.0
    successful = [item for item in valid if item.get("passed") is True]
    sample_sufficient = len(valid) >= MIN_REPORTING_OBSERVATIONS and window_days >= MIN_REPORTING_WINDOW_DAYS
    return {
        "observation_count": len(valid),
        "raw_observation_count": len(observations),
        "valid_observation_count": len(valid),
        "measurement_error_count": len(observations) - len(valid),
        "observation_window": {
            "started_at": first.isoformat() if first else None,
            "ended_at": last.isoformat() if last else None,
            "days": window_days,
        },
        "last_successful_probe": successful[-1].get("checked_at") if successful else None,
        "latest_probe_result": (
            {
                "checked_at": valid[-1].get("checked_at"),
                "passed": valid[-1].get("passed"),
                "target": valid[-1].get("target"),
            }
            if valid
            else None
        ),
        "minimum_observations": MIN_REPORTING_OBSERVATIONS,
        "minimum_window_days": MIN_REPORTING_WINDOW_DAYS,
        "sample_sufficient": sample_sufficient,
        "reporting_eligible": sample_sufficient,
        "observed_reachability_rate": (
            round(len(successful) / len(valid), 4) if sample_sufficient and valid else None
        ),
        "status": "Sufficient monitoring history" if sample_sufficient else "Insufficient monitoring history",
    }


def _readiness_passed(checks: list[dict[str, object]]) -> bool:
    if not all(item.get("http_status") == 200 and isinstance(item.get("json"), dict) for item in checks):
        return False
    live, ready, benchmark, evidence = (item["json"] for item in checks)
    return bool(
        live.get("status") in {"ok", "alive", "live"}
        and (ready.get("ready") is True or ready.get("status") in {"ok", "ready"})
        and benchmark.get("promotion_gate", {}).get("status") == "eligible_for_review"
        and evidence.get("uw_summary", {}).get("ad_records") == 500
    )


def record_probe(base_url: str, output: Path) -> dict[str, object]:
    base = base_url.rstrip("/")
    paths = ("/api/health/live", "/api/health/ready", "/api/benchmark-lab", "/api/public-evidence")
    checks = [_get(f"{base}{path}") for path in paths]
    passed = _readiness_passed(checks)
    observation = {
        "checked_at": datetime.now(UTC).isoformat(),
        "target": base,
        "passed": passed,
        "measurement_valid": all(isinstance(item.get("http_status"), int) for item in checks),
        "checks": [
            {
                "url": item["url"],
                "http_status": item["http_status"],
                "latency_ms": item["latency_ms"],
                "error": item["error"],
            }
            for item in checks
        ],
    }
    history = {"measurement_scope": "external_api_reachability", "observations": []}
    if output.exists():
        history = json.loads(output.read_text(encoding="utf-8"))
    history["observations"] = [*history.get("observations", []), observation][-1000:]
    history["summary"] = summarize_history(history["observations"])
    history["claim_boundary"] = "Public endpoint reachability; not reviewer decision SLA and not a contractual availability SLA."
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(history, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return observation


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    observation = record_probe(args.url, args.output)
    print(json.dumps(observation, indent=2))
    if not observation["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
