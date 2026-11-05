from src.risk.policy_retriever import general_policy_guidance, load_policy_rules, retrieve_policy_rules


def test_policy_knowledge_base_has_sources() -> None:
    rules = load_policy_rules()
    assert len(rules) >= 10
    assert all(rule.source_url.startswith("https://") for rule in rules)
    assert all(rule.last_checked != "unknown" for rule in rules)
    assert all(
        rule.authority_scope
        in {
            "official_policy_or_regulator_guidance",
            "official_regulator_guidance",
            "official_platform_policy",
            "analyst_authored_heuristic",
        }
        for rule in rules
    )


def test_general_fallback_and_analyst_heuristic_have_truthful_source_semantics() -> None:
    rules = {rule.rule_id: rule for rule in load_policy_rules()}
    assert rules["FTC-TRUTH-001"].source_url == (
        "https://www.ftc.gov/business-guidance/advertising-marketing"
    )
    assert "tiktok-ads-policy-ad-format-and-functionality" in rules["TT-LANDING-001"].source_url
    mandarin = rules["AS-ZH-EVASION-001"]
    assert mandarin.authority_scope == "analyst_authored_heuristic"
    assert mandarin.source_name.startswith("AdShield analyst-authored")
    assert "not a TikTok policy rule" in mandarin.summary


def test_retrieval_returns_category_rule() -> None:
    rules = retrieve_policy_rules("Financial Scam / High-Risk Financial Services")
    assert rules
    assert all(rule.category == "Financial Scam / High-Risk Financial Services" for rule in rules)
    # The corpus is multi-platform: the financial category is backed by more than one publisher.
    assert len({rule.source_name for rule in rules}) >= 2


def test_corpus_is_platform_neutral() -> None:
    """No single publisher should dominate the policy knowledge base."""
    rules = load_policy_rules()
    publishers = {"tiktok": 0, "meta": 0, "google": 0, "ftc": 0}
    for rule in rules:
        url = rule.source_url.lower()
        if "tiktok" in url:
            publishers["tiktok"] += 1
        elif "meta.com" in url or "facebook" in url:
            publishers["meta"] += 1
        elif "google" in url:
            publishers["google"] += 1
        elif "ftc.gov" in url:
            publishers["ftc"] += 1
    # At least three distinct major publishers are represented.
    assert sum(count > 0 for count in publishers.values()) >= 3


def test_retrieval_returns_source_linked_rules() -> None:
    """Retrieved rules must carry a usable source link and human-readable provenance."""
    rules = retrieve_policy_rules("Health / Weight Loss / Pharmaceuticals Risk")
    assert rules
    for rule in rules:
        assert rule.source_url.startswith("https://")
        assert rule.source_name.strip()
        assert rule.summary.strip()
        assert rule.last_checked != "unknown"


def test_unknown_category_returns_no_misleading_policy_fallback() -> None:
    rules = retrieve_policy_rules("Nonexistent Category")
    assert rules == []
    guidance = general_policy_guidance()
    assert guidance
    assert guidance[0].rule_id == "FTC-TRUTH-001"


def test_policy_corpus_file_io_is_cached() -> None:
    """Parsing the markdown corpus is cached so per-case scoring does not re-read disk."""
    from src.risk.policy_retriever import _load_policy_rules_cached, load_policy_rules
    _load_policy_rules_cached.cache_clear()
    first = load_policy_rules()
    hits_before = _load_policy_rules_cached.cache_info().hits
    second = load_policy_rules()
    info = _load_policy_rules_cached.cache_info()
    assert info.hits > hits_before, "second load should hit the cache instead of re-reading files"
    assert [r.rule_id for r in first] == [r.rule_id for r in second]
    # Callers receive independent lists; mutating one must not corrupt the cached corpus.
    first.clear()
    assert len(load_policy_rules()) == len(second)
