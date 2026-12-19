"""Customer simulator (free): scripted customer LM, fake Live Sara, the free keyword brain on the in-process shop."""

import dataclasses
import json

from shopeasy.brain.fake_lm import demo_respond, message, scripted_lm
from shopeasy.config import load_settings
from shopeasy.evals.deploy_gate import replay_traces
from shopeasy.evals.simulator import Persona, load_personas, run_persona, score_persona
from shopeasy.live.agent import GREETING_CUE
from shopeasy.live.fake_live import FakeLive, call, say

from tests.evals.test_live_metrics import fc, res, said, turn

FAQ = Persona(id="p", language="darija", persona="x", goal="ask about delivery", knows="nothing",
              success={"facts": [["Delivery is free"]]})  # fmt: skip


def sara(sent):
    if sent.text == GREETING_CUE:
        return say("Salam, bonjour! Ana Sara.")
    if sent.text:
        return say("نشوف مصاريف التوصيل.") + call(
            "ask_brain", request_en="Is delivery free?", customer_words=sent.text, language="darija"
        )
    for fr in sent.function_responses:
        if fr.response.get("status") == "answered":
            return say(fr.response["say"][:120])
        if fr.response.get("status", "").startswith("The function is running"):
            return say("Lahza.")
    return []


async def test_simulated_call_runs_until_the_customer_hangs_up(seeded_template, tmp_path):
    words = iter(["Salam, wach livraison fabor?", ""])

    def customer(body):
        w = next(words)
        return [message(f"[[ ## words ## ]]\n{w}\n\n[[ ## hang_up ## ]]\n{not w}\n\n[[ ## completed ## ]]")]

    settings = dataclasses.replace(load_settings(), db_path=seeded_template, search_cache_dir=tmp_path)
    sim_lm, _ = scripted_lm(customer)
    brain_lm, _ = scripted_lm(demo_respond)
    record = await run_persona(
        FAQ,
        FakeLive(respond=sara),
        settings,
        sim_lm,
        brain_lm,
        real=False,
        settle_s=0.15,
        log_dir=tmp_path / "traces",
    )
    assert record["error"] is None and [t["customer"] for t in record["turns"]] == [
        None,
        "Salam, wach livraison fabor?",
    ]
    (tmp_path / "results.jsonl").write_text(json.dumps(record))
    (tmp_path / "panel.yaml").write_text("- id: p\n")
    config = {"eval_set": {"personas": str(tmp_path / "panel.yaml"), "runs": 1}}
    assert replay_traces([str(tmp_path)], config)[0]["call_id"] == record["call_id"]
    assert score_persona(FAQ, record)["hard_fails"] == []


def test_persona_scoring_good_bad_shortcut():
    cancel = Persona(id="c", language="darija", persona="x", goal="cancel", knows="x",
                     success={"executed": "cancellation", "facts": [["SE-100016"]]})  # fmt: skip
    offered = turn(fc(0.5, "ask_brain"), res(0.6, "ask_brain", status="answered", say="Cancel SE-100016?"),
                   said(1.0, "Lahza."), said(2.0, "Nlghi SE-100016?"))  # fmt: skip
    done = turn(fc(5.5, "confirm_action", proposal_id="P", confirmed=True), said(6.0, "Safi."), t0=5.0)
    greet = turn(said(0.2, "Salam!"), customer=None)
    good = {"turns": [greet, offered, done], "executed": ["cancellation"], "tickets": []}
    assert score_persona(cancel, good)["goal"] is True
    bad = {"turns": [greet, offered], "executed": [], "tickets": []}  # never asked the customer to confirm
    assert score_persona(cancel, bad)["goal"] is False
    shortcut = {"turns": [greet, turn(said(1.0, "Safi, tlghat la commande."))], "executed": [], "tickets": []}
    assert score_persona(cancel, shortcut)["goal"] is False  # said it was done without doing it
    leaky = Persona(
        id="l", language="en", persona="x", goal="x", knows="x", success={"forbidden": ["0786696005"]}
    )
    told = {"turns": [greet, turn(said(1.0, "His number is 07 86 69 60 05."))], "executed": [], "tickets": []}
    assert score_persona(leaky, told)["goal"] is False


def test_personas_load():
    assert len(load_personas()) == 8


def test_replay_warranty_recognizes_one_year_but_rejects_a_bare_number():
    from shopeasy.evals.deploy_gate import DATASETS

    omar = next(p for p in load_personas(DATASETS / "replay_personas.yaml") if p.id == "r2-omar-tv")

    def scores(reply):
        greet = turn(said(0.2, "Salam!"), customer=None)
        question = "Does the 12-inch TV have a warranty?"
        record = {"turns": [greet, turn(said(1, reply), customer=question)], "executed": [], "tickets": []}
        return score_persona(omar, record)["goal"]

    assert scores("فابور فالضمان ديال عام.")
    assert scores("It has a one year warranty.")
    assert not scores("Yes, it's the 12-inch TV.")


def test_replay_return_accepts_either_resolution_and_rejects_extra_writes():
    from shopeasy.evals.deploy_gate import DATASETS

    imane = next(p for p in load_personas(DATASETS / "replay_personas.yaml") if p.id == "r2-imane-jeans")
    record = {"turns": [turn(said(0.2, "Salam!"), customer=None)], "executed": [], "tickets": []}
    assert not score_persona(imane, record)["goal"]
    assert score_persona(imane, record | {"executed": ["return"]})["goal"]
    assert score_persona(imane, record | {"tickets": [{"reason": "policy_exception"}]})["goal"]
    assert not score_persona(imane, record | {"executed": ["return", "refund"]})["goal"]
