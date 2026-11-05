from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

from scripts import record_availability_probe as probe


def _observation(day: int, *, passed: bool = True) -> dict[str, object]:
    checked_at = datetime(2026, 1, 1, tzinfo=UTC) + timedelta(days=day)
    return {
        "checked_at": checked_at.isoformat(),
        "target": "https://example.test",
        "passed": passed,
        "measurement_valid": True,
        "checks": [],
    }


def test_history_withholds_reachability_until_count_and_window_are_sufficient() -> None:
    too_few = probe.summarize_history([_observation(day) for day in range(27)])
    short_window = probe.summarize_history([_observation(day // 2) for day in range(28)])

    assert too_few["sample_sufficient"] is False
    assert too_few["observed_reachability_rate"] is None
    assert too_few["status"] == "Insufficient monitoring history"
    assert short_window["sample_sufficient"] is False
    assert short_window["observed_reachability_rate"] is None


def test_history_reports_only_after_28_observations_spanning_28_days() -> None:
    observations = [_observation(day, passed=day != 9) for day in range(29)]
    summary = probe.summarize_history(observations)

    assert summary["sample_sufficient"] is True
    assert summary["valid_observation_count"] == 29
    assert summary["observation_window"]["days"] == 28.0
    assert summary["observed_reachability_rate"] == round(28 / 29, 4)
    assert summary["latest_probe_result"]["passed"] is True


def test_failed_probe_is_appended_and_summarized(monkeypatch, tmp_path) -> None:
    output = tmp_path / "history.json"
    output.write_text(json.dumps({"observations": [_observation(0)]}), encoding="utf-8")

    monkeypatch.setattr(
        probe,
        "_get",
        lambda url: {
            "url": url,
            "http_status": 402,
            "latency_ms": 1.0,
            "json": None,
            "error": "HTTPError: payment required",
        },
    )

    observation = probe.record_probe("https://example.test", output)
    history = json.loads(output.read_text(encoding="utf-8"))

    assert observation["passed"] is False
    assert history["summary"]["observation_count"] == 2
    assert history["summary"]["latest_probe_result"]["passed"] is False
    assert history["summary"]["last_successful_probe"] == _observation(0)["checked_at"]


def test_naive_timestamps_are_not_treated_as_valid_monitoring_evidence() -> None:
    summary = probe.summarize_history(
        [{"checked_at": "2026-01-01T00:00:00", "target": "https://example.test", "passed": True}]
    )

    assert summary["observation_count"] == 0
    assert summary["raw_observation_count"] == 1
    assert summary["valid_observation_count"] == 0
    assert summary["sample_sufficient"] is False


def test_client_measurement_error_is_excluded_from_reachability_evidence() -> None:
    valid = _observation(0, passed=False)
    invalid = {
        **_observation(1, passed=False),
        "measurement_valid": False,
        "checks": [{"http_status": None, "error": "certificate verification failed"}],
    }
    summary = probe.summarize_history([valid, invalid])

    assert summary["raw_observation_count"] == 2
    assert summary["valid_observation_count"] == 1
    assert summary["measurement_error_count"] == 1
    assert summary["latest_probe_result"]["checked_at"] == valid["checked_at"]
