from types import SimpleNamespace

from src.ingest import fetch_meta_ads as connector


def test_failed_query_cannot_publish_unaccounted_pages(tmp_path, monkeypatch):
    settings = SimpleNamespace(
        raw_dir=tmp_path, meta_ad_countries=["FR"], meta_ad_types=["ALL"],
        meta_graph_api_version="v1", meta_access_token="fixture", meta_max_pages_per_query=3,
    )
    monkeypatch.setattr(connector, "settings", settings)
    monkeypatch.setattr(connector, "KEYWORDS", ["first", "second"])
    responses = iter([
        {"data": [{"id": "1"}], "paging": {"next": "fixture"}},
        {"error": {"code": 403, "message": "query rejected"}},
        {"data": [{"id": "2"}]},
    ])
    monkeypatch.setattr(connector, "_request", lambda *_: next(responses))
    result = connector.fetch_meta_ads()
    assert result["status"] == "partial"
    assert result["total_records"] == 1
    pages = list((tmp_path / "meta_ads").glob("*/*__p*.json"))
    assert len(pages) == 1
    assert "second" in pages[0].name


def test_failed_refresh_preserves_existing_output(tmp_path, monkeypatch):
    import pytest

    from src.transform.normalize_ads import normalize_ads

    settings = SimpleNamespace(
        raw_dir=tmp_path, meta_ad_countries=["FR"], meta_ad_types=["ALL"],
        meta_graph_api_version="v1", meta_access_token="fixture", meta_max_pages_per_query=3,
    )
    monkeypatch.setattr(connector, "settings", settings)
    monkeypatch.setattr(connector, "KEYWORDS", ["first"])
    payload = {"data": [{"id": "1"}], "paging": {"next": "repeated"}}
    monkeypatch.setattr(connector, "_request", lambda *_: payload)
    assert connector.fetch_meta_ads()["status"] == "failed"
    output = tmp_path / "ads.parquet"
    output.write_bytes(b"existing")
    with pytest.raises(RuntimeError, match="ingestion failed"):
        normalize_ads(raw_dir=tmp_path, processed_dir=tmp_path)
    assert output.read_bytes() == b"existing"
