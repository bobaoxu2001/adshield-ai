from types import SimpleNamespace

import duckdb
from fastapi.testclient import TestClient

from src.app import repository
from src.app.api import app


def _empty_schema_clone(source_path, target_path) -> None:
    escaped = str(source_path).replace("'", "''")
    with duckdb.connect(str(target_path)) as db:
        db.execute(f"ATTACH '{escaped}' AS source (READ_ONLY)")
        for table in sorted(repository.REQUIRED_TABLES):
            db.execute(f"CREATE TABLE {table} AS SELECT * FROM source.{table} WHERE false")
        db.execute("DETACH source")


def test_empty_mart_fails_readiness_and_endpoint_returns_503(tmp_path, monkeypatch) -> None:
    source_path = repository.settings.db_path
    empty_path = tmp_path / "empty.duckdb"
    _empty_schema_clone(source_path, empty_path)
    monkeypatch.setattr(repository, "settings", SimpleNamespace(db_path=empty_path))

    result = repository.readiness_health()
    assert result["missing_tables"] == []
    assert result["missing_columns"] == {}
    assert result["checks"]["cfpb_rows_present"] is False
    assert result["checks"]["score_rows_present"] is False
    assert result["checks"]["snapshot_revision_identifiable"] is False
    assert result["ready"] is False

    response = TestClient(app).get("/api/health/ready")
    assert response.status_code == 503
    assert response.json()["status"] == "unready"


def test_liveness_does_not_depend_on_database_readiness(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(repository, "settings", SimpleNamespace(db_path=tmp_path / "missing.duckdb"))
    response = TestClient(app).get("/api/health/live")
    assert response.status_code == 200
    assert response.json()["live"] is True


def test_current_snapshot_has_identifiable_revision_and_integrity_checks() -> None:
    result = repository.readiness_health()
    assert result["ready"] is True
    assert len(result["snapshot_revision"]) == 64
    assert result["orphan_score_records"] == 0
    assert result["invalid_evidence_json_records"] == 0
    assert result["invalid_cfpb_text_semantics"] == 0
