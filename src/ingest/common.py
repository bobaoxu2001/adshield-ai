from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any


def timestamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")


def sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def write_manifest(folder: Path, payload: dict[str, Any]) -> Path:
    path = folder / "manifest.json"
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


@contextmanager
def staged_run(root: Path) -> Iterator[Path]:
    """Publish one complete directory, keeping in-flight pages outside run discovery."""
    root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=root.parent, prefix=f".{root.name}-") as tmp:
        folder = Path(tmp) / "pages"
        folder.mkdir()
        yield folder
        if not (folder / "manifest.json").is_file():
            raise RuntimeError("An ingestion run must have a manifest before publication")
        # Keep compatibility with existing second-granularity sort order.
        run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ-%f")
        folder.rename(root / run_id)
