from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import requests

from src.config import settings
from src.ingest.common import staged_run, write_manifest

QUERY_ENDPOINT = "https://open.tiktokapis.com/v2/research/adlib/ad/query/"
DETAIL_ENDPOINT = "https://open.tiktokapis.com/v2/research/adlib/ad/detail/"
DOCUMENTATION = "https://developers.tiktok.com/doc/commercial-content-api-query-ads"
FIELDS = (
    "ad.id,ad.first_shown_date,ad.last_shown_date,ad.status,ad.status_statement,"
    "ad.videos,ad.image_urls,ad.reach,advertiser.business_id,advertiser.business_name,"
    "advertiser.paid_for_by"
)


def _request(token: str, body: dict[str, Any]) -> dict[str, Any]:
    response = requests.post(
        QUERY_ENDPOINT,
        params={"fields": FIELDS},
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json=body,
        timeout=90,
    )
    response.raise_for_status()
    payload = response.json()
    error = payload.get("error") or {}
    if error.get("code") not in (None, "ok"):
        raise RuntimeError(f"TikTok Commercial Content API error: {error.get('message') or error.get('code')}")
    return payload


def fetch_tiktok_commercial_ads(
    *,
    country_code: str = "FR",
    search_term: str = "financial services",
    start_date: date | None = None,
    end_date: date | None = None,
    max_pages: int = 3,
) -> dict[str, object]:
    if max_pages < 1:
        raise ValueError("max_pages must be positive")
    with staged_run(settings.raw_dir / "tiktok_commercial_ads") as out:
        return _collect_ads(out, country_code, search_term, start_date, end_date, max_pages)


def _collect_ads(
    out: Path, country_code: str, search_term: str, start_date: date | None, end_date: date | None, max_pages: int,
) -> dict[str, object]:
    retrieved_at = datetime.now(UTC).isoformat()
    token = settings.tiktok_research_access_token
    start = start_date or date.today() - timedelta(days=30)
    end = end_date or date.today()
    if not token:
        manifest = {
            "source": "TikTok Commercial Content API",
            "endpoint": QUERY_ENDPOINT,
            "documentation": DOCUMENTATION,
            "retrieved_at": retrieved_at,
            "status": "skipped_approval_token_required",
            "record_count": 0,
            "required_scope": "research.adlib.basic",
            "truth_boundary": "No TikTok records are substituted when approved research access is absent.",
        }
        write_manifest(out, manifest)
        print("TikTok Commercial Content API: skipped (approved research token is not configured)")
        return manifest

    body: dict[str, Any] = {
        "filters": {
            "ad_published_date_range": {"min": start.strftime("%Y%m%d"), "max": end.strftime("%Y%m%d")},
            "country_code": country_code.upper(),
        },
        "search_term": search_term[:50],
        "search_type": "fuzzy_phrase",
        "max_count": 50,
    }
    records = pages = 0
    seen = set()
    has_more = False
    for page in range(1, max_pages + 1):
        payload = _request(token, body)
        data = payload.get("data")
        page_rows = data.get("ads") if isinstance(data, dict) else None
        if not isinstance(page_rows, list) or any(not isinstance(item, dict) for item in page_rows):
            raise RuntimeError("Invalid records in TikTok response")
        records += len(page_rows)
        pages = page
        (out / f"page-{page}.json").write_text(json.dumps({"data": {"ads": page_rows}}, ensure_ascii=False, indent=2), encoding="utf-8")
        has_more = data.get("has_more", False)
        if not isinstance(has_more, bool):
            raise RuntimeError("Invalid has_more in TikTok response")
        if not has_more:
            break
        cursor = data.get("search_id")
        if not isinstance(cursor, str) or not cursor or cursor in seen:
            raise RuntimeError("Missing or repeated TikTok pagination cursor")
        seen.add(cursor)
        body["search_id"] = cursor

    manifest = {
        "source": "Official TikTok Commercial Content API",
        "endpoint": QUERY_ENDPOINT,
        "documentation": DOCUMENTATION,
        "retrieved_at": retrieved_at,
        "status": "partial" if has_more else ("complete" if records else "complete_no_records"),
        "record_count": records,
        "pages": pages,
        "country_code": country_code.upper(),
        "search_term": search_term[:50],
        "date_range": {"min": start.isoformat(), "max": end.isoformat()},
        "required_scope": "research.adlib.basic",
    }
    write_manifest(out, manifest)
    print(f"TikTok Commercial Content API: saved {records} public ad records")
    return manifest


if __name__ == "__main__":
    fetch_tiktok_commercial_ads()
