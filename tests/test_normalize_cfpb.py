import json
from types import SimpleNamespace

import pandas as pd

from src.transform import normalize_cfpb as module


def test_public_narrative_and_structured_summary_remain_semantically_distinct(tmp_path, monkeypatch) -> None:
    raw_dir = tmp_path / "raw"
    processed_dir = tmp_path / "processed"
    run = raw_dir / "cfpb" / "20260101T000000Z"
    run.mkdir(parents=True)
    pd.DataFrame([
        {
            "Complaint ID": "1",
            "Product": "Credit card",
            "Issue": "Billing dispute",
            "Sub-issue": "Unexpected charge",
            "Consumer complaint narrative": "Original public words from the consumer.",
            "Date received": "2026-01-01",
        },
        {
            "Complaint ID": "2",
            "Product": "Debt collection",
            "Issue": "Communication tactics",
            "Sub-issue": "Frequent calls",
            "Consumer complaint narrative": "",
            "Date received": "2026-01-02",
        },
        {
            "Complaint ID": "3",
            "Product": "Payday loan",
            "Issue": "Unexpected fees",
            "Sub-issue": "",
            "Consumer complaint narrative": "",
            "Date received": "2026-01-03",
        },
    ]).to_csv(run / "cfpb_complaints.csv", index=False)
    (run / "manifest.json").write_text(json.dumps({
        "official_source_page": "https://example.test/cfpb",
        "retrieval_path": "official_api",
        "retrieved_at": "2026-01-03T00:00:00+00:00",
    }), encoding="utf-8")
    monkeypatch.setattr(module, "settings", SimpleNamespace(raw_dir=raw_dir, processed_dir=processed_dir))

    frame = module.normalize_cfpb().set_index("case_id")
    public = frame.loc["cfpb-1"]
    summary = frame.loc["cfpb-2"]
    assert bool(public["has_public_narrative"]) is True
    assert public["text_kind"] == "public_narrative"
    assert public["public_narrative"] == "Original public words from the consumer."
    assert pd.isna(public["structured_summary"])
    assert bool(summary["has_public_narrative"]) is False
    assert summary["text_kind"] == "structured_summary"
    assert pd.isna(summary["public_narrative"])
    assert summary["structured_summary"] == "Debt collection. Issue: Communication tactics. Detail: Frequent calls"
    assert summary["case_text"] == summary["structured_summary"]
    assert frame.loc["cfpb-3", "structured_summary"] == "Payday loan. Issue: Unexpected fees"
