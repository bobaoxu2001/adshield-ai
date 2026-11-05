from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from src.config import settings


@dataclass(frozen=True)
class PolicyRule:
    rule_id: str
    category: str
    title: str
    summary: str
    source_name: str
    source_url: str
    last_checked: str
    authority_scope: str


@lru_cache(maxsize=8)
def _load_policy_rules_cached(policy_dir_str: str) -> tuple[PolicyRule, ...]:
    """Parse the markdown policy corpus once per directory.

    Policy files are static at runtime, so the file I/O is cached keyed by directory.
    `score_case` retrieves rules for every case; without this cache a single mart build
    re-reads the whole corpus tens of thousands of times.
    """
    policy_dir = Path(policy_dir_str)
    rules: list[PolicyRule] = []
    for path in sorted(policy_dir.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        meta = dict(re.findall(r"^([a-z_]+):\s*(.+)$", text, flags=re.MULTILINE))
        summary_match = re.search(r"## Summary\s+(.+?)(?:\n##|\Z)", text, flags=re.DOTALL)
        rules.append(PolicyRule(
            rule_id=meta.get("rule_id", path.stem),
            category=meta.get("category", "Deceptive / Misleading Claims"),
            title=meta.get("title", path.stem.replace("_", " ").title()),
            summary=" ".join((summary_match.group(1) if summary_match else text).split()),
            source_name=meta.get("source_name", "Public policy guidance"),
            source_url=meta.get("source_url", ""),
            last_checked=meta.get("last_checked", "unknown"),
            authority_scope=meta.get("authority_scope", "official_policy_or_regulator_guidance"),
        ))
    return tuple(rules)


def load_policy_rules(policy_dir: Path | None = None) -> list[PolicyRule]:
    policy_dir = policy_dir or settings.policy_dir
    # A fresh list is returned each call so callers can never mutate the cached corpus.
    return list(_load_policy_rules_cached(str(policy_dir)))


def retrieve_policy_rules(category: str, limit: int = 3) -> list[PolicyRule]:
    """Return only rules mapped to the requested category.

    An empty result is an intentional fail-closed state. Unknown or unmapped categories must
    never silently inherit deceptive-claims rules because that would turn generic guidance into
    a fabricated category-specific match.
    """
    rules = load_policy_rules()
    matches = [rule for rule in rules if rule.category == category]
    return matches[:limit]


def general_policy_guidance(limit: int = 1) -> list[PolicyRule]:
    """Return narrowly scoped general advertising guidance, never a category match."""
    rules = load_policy_rules()
    preferred = [rule for rule in rules if rule.rule_id == "FTC-TRUTH-001"]
    return preferred[:limit]
