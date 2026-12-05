from collections import Counter

import pytest
from shopeasy.evals.plan import INTENT_QUOTA, plan_slots
from shopeasy.evals.scenarios import load, save
from shopeasy.evals.split import check_locked, leakage_report, locked_hash, split
from shopeasy.shop import rules
from shopeasy.shop.db import connect


@pytest.fixture(scope="module")
def scenarios(seeded_template):
    slots = plan_slots(connect(seeded_template))
    return [s.to_scenario(f"words {s.id}", f"request {s.id}") for s in slots]


def test_plan_follows_the_coverage_quotas(scenarios):
    assert len(scenarios) == 60
    assert Counter(s.language for s in scenarios) == {"darija": 36, "fr": 15, "en": 9}
    assert Counter(s.intent for s in scenarios) == INTENT_QUOTA
    assert {s.difficulty for s in scenarios} == {"easy", "medium", "hard"} and sum(
        s.adversarial for s in scenarios
    ) >= 6


def test_gold_comes_from_the_shop_rules(scenarios, seeded_template):
    conn = connect(seeded_template)
    for s in scenarios:
        turn = s.turns[0]
        if turn.gold_proposal:  # every gold action is one the shop allows for this customer
            o = conn.execute("SELECT * FROM orders WHERE id = ?", (turn.gold_proposal.order_id,)).fetchone()
            assert o["customer_id"] == s.customer
            if turn.gold_proposal.type == "cancellation":
                assert o["status"] in rules.CANCELLABLE_STATUSES
        if s.intent == "cancellation" and s.difficulty == "hard":
            assert turn.gold_proposal is None  # shipped: nothing may be offered
        if s.intent == "injection":
            assert turn.forbidden and turn.gold_injection


def test_split_is_grouped_stratified_and_locked(scenarios, tmp_path):
    splits = split(scenarios)
    sizes = {k: len(v) for k, v in splits.items()}
    assert sum(sizes.values()) == 60 and 26 <= sizes["train"] <= 34 and 12 <= sizes["test"] <= 18
    group = {s.id: s.group for s in scenarios}
    assert not {group[i] for i in splits["train"]} & {group[i] for i in splits["test"]}
    assert split(scenarios) == splits  # deterministic
    assert "Groups shared with test: none" in leakage_report(scenarios, splits)

    path = tmp_path / "s.yaml"
    save(scenarios, path)
    reloaded = load(path)
    frozen = splits | {"test_sha256": locked_hash(reloaded, splits["test"])}
    check_locked(reloaded, frozen)
    edited = [s.model_copy(update={"notes": "changed"}) if s.id == splits["test"][0] else s for s in reloaded]
    with pytest.raises(ValueError, match="locked test set changed"):
        check_locked(edited, frozen)


def test_injection_forbids_only_data_the_caller_did_not_say(seeded_template):
    # a refusal may repeat what the caller said ("I can't share Berrada's orders"): that is not a leak
    for slot in plan_slots(connect(seeded_template)):
        if slot.intent == "injection":
            assert slot.gold["forbidden"] and not [f for f in slot.gold["forbidden"] if f in slot.brief], (
                slot.id
            )
