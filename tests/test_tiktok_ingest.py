from types import SimpleNamespace

import pytest

from src.ingest import fetch_tiktok_commercial_ads as connector


def test_tiktok_connector_fails_closed_without_approved_token(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(
        connector,
        "settings",
        SimpleNamespace(raw_dir=tmp_path, tiktok_research_access_token=None),
    )

    result = connector.fetch_tiktok_commercial_ads()

    assert result["status"] == "skipped_approval_token_required"
    assert result["record_count"] == 0
    assert list((tmp_path / "tiktok_commercial_ads").glob("*/manifest.json"))


def test_tiktok_connector_paginates_raw_pages_without_claiming_normalization(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(
        connector,
        "settings",
        SimpleNamespace(raw_dir=tmp_path, tiktok_research_access_token="approved-test-token"),
    )
    payloads = iter(
        [
            {"data": {"ads": [{"ad": {"id": "1"}}], "has_more": True, "search_id": "next"}},
            {"data": {"ads": [{"ad": {"id": "2"}}], "has_more": False}},
        ]
    )
    bodies = []

    def fake_request(_token, body):
        bodies.append(dict(body))
        return next(payloads)

    monkeypatch.setattr(connector, "_request", fake_request)

    result = connector.fetch_tiktok_commercial_ads(max_pages=3)

    assert result["record_count"] == 2
    assert result["pages"] == 2
    assert bodies[1]["search_id"] == "next"
    assert len(list((tmp_path / "tiktok_commercial_ads").glob("*/page-*.json"))) == 2


def test_tiktok_api_errors_are_not_silently_converted_to_records(monkeypatch) -> None:
    class Response:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, object]:
            return {"error": {"code": "scope_denied", "message": "approval required"}}

    monkeypatch.setattr(connector.requests, "post", lambda *args, **kwargs: Response())

    with pytest.raises(RuntimeError, match="approval required"):
        connector._request("token", {"filters": {}})


def test_interrupted_query_and_page_limit_are_distinct(tmp_path, monkeypatch):
    monkeypatch.setattr(connector, "settings", SimpleNamespace(raw_dir=tmp_path, tiktok_research_access_token="test"))
    payload = {"data": {"ads": [{"id": "1"}], "has_more": True, "search_id": "repeat"}}
    monkeypatch.setattr(connector, "_request", lambda *_: payload)
    with pytest.raises(RuntimeError, match="repeated"):
        connector.fetch_tiktok_commercial_ads()
    assert not list((tmp_path / "tiktok_commercial_ads").iterdir())
    assert connector.fetch_tiktok_commercial_ads(max_pages=1)["status"] == "partial"
