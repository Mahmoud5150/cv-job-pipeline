from cv_pipeline.preferences import PreferenceStore


def test_propose_rule_requires_threshold():
    store = PreferenceStore()
    for i in range(2):
        store.add_removal(f"job{i}", f"Senior Role {i}", "Acme", "Seniority Mismatch",
                           matched_attribute=("company", "Acme"))
    proposed = store.propose_rules(threshold=3)
    assert proposed == []  # only 2 removals share the pattern, threshold is 3


def test_propose_rule_fires_at_threshold():
    store = PreferenceStore()
    for i in range(3):
        store.add_removal(f"job{i}", f"Senior Role {i}", "Acme", "Seniority Mismatch",
                           matched_attribute=("company", "Acme"))
    proposed = store.propose_rules(threshold=3)
    assert len(proposed) == 1
    assert proposed[0].status == "proposed"
    assert proposed[0].supporting_count == 3


def test_proposed_rule_never_auto_applied():
    store = PreferenceStore()
    for i in range(3):
        store.add_removal(f"job{i}", f"Role {i}", "Acme", "Stack Mismatch",
                           matched_attribute=("company", "Acme"))
    store.propose_rules(threshold=3)
    kept, excluded = store.apply_accepted_rules([{"title": "New Role", "company": "Acme"}])
    assert len(excluded) == 0  # not accepted yet -> nothing auto-excluded
    assert len(kept) == 1


def test_accepting_a_rule_applies_it():
    store = PreferenceStore()
    for i in range(3):
        store.add_removal(f"job{i}", f"Role {i}", "Acme", "Stack Mismatch",
                           matched_attribute=("company", "Acme"))
    rules = store.propose_rules(threshold=3)
    store.decide(rules[0].rule_id, accept=True)
    kept, excluded = store.apply_accepted_rules([
        {"title": "New Acme Role", "company": "Acme"},
        {"title": "Other Co Role", "company": "OtherCo"},
    ])
    assert len(excluded) == 1
    assert excluded[0]["company"] == "Acme"
    assert excluded[0]["auto_excluded_by_rule"] == rules[0].rule_id
    assert len(kept) == 1
    assert kept[0]["company"] == "OtherCo"


def test_rejecting_a_rule_never_applies_it():
    store = PreferenceStore()
    for i in range(3):
        store.add_removal(f"job{i}", f"Role {i}", "Acme", "Stack Mismatch",
                           matched_attribute=("company", "Acme"))
    rules = store.propose_rules(threshold=3)
    store.decide(rules[0].rule_id, accept=False)
    kept, excluded = store.apply_accepted_rules([{"title": "New Acme Role", "company": "Acme"}])
    assert len(excluded) == 0
    assert len(kept) == 1


def test_propose_rules_does_not_reraise_same_pattern_twice():
    store = PreferenceStore()
    for i in range(3):
        store.add_removal(f"job{i}", f"Role {i}", "Acme", "Stack Mismatch",
                           matched_attribute=("company", "Acme"))
    first = store.propose_rules(threshold=3)
    assert len(first) == 1
    second = store.propose_rules(threshold=3)
    assert second == []  # already proposed once, don't re-propose every call


def test_save_and_load_roundtrip(tmp_path):
    store = PreferenceStore()
    store.add_removal("job1", "Role", "Acme", "Seniority Mismatch", "too senior for me",
                       matched_attribute=("company", "Acme"))
    path = tmp_path / "prefs.json"
    store.save(path)
    loaded = PreferenceStore.load(path)
    assert len(loaded.removals) == 1
    assert loaded.removals[0].matched_attribute == ("company", "Acme")
