"""Live judges' plumbing on the scripted fake LM (free): which turns get judged, and verdicts that save as JSON."""

import json

from shopeasy.brain.fake_lm import message, scripted_lm
from shopeasy.evals.live_judges import judge_live_call

from tests.evals.test_live_metrics import ANSWER, fc, res, said, turn


def respond(body):
    if "customer_words" in json.dumps(body):  # LanguageMatch
        return [message("[[ ## plan ## ]]\nSame mix.\n\n[[ ## matches ## ]]\nTrue\n\n[[ ## completed ## ]]")]
    return [message('[[ ## facts ## ]]\n["arrives on 3 December"]\n\n[[ ## completed ## ]]')]


async def test_judges_run_on_customer_turns_and_relay_only_after_an_answer():
    record = {"turns": [
        turn(said(0.5, "Salam, bonjour!"), customer=None),  # greeting: no customer words, not judged
        turn(said(1.0, "Mrhba!"), customer="salam"),  # small talk: language only
        turn(fc(0.5, "ask_brain"), res(0.7, "ask_brain", **ANSWER), said(1.0, "Lahza."), said(3.0, "Tlata d dujanbir."),
             customer="fin wslat commande?"),  # fmt: skip
        turn(customer="allo?"),  # Sara said nothing: not judged
    ]}  # fmt: skip
    lm, transport = scripted_lm(respond)
    verdicts = json.loads(json.dumps(await judge_live_call(record, lm)))  # saved into the record as-is
    assert set(verdicts) == {"1", "2"}
    assert verdicts["1"] == {"language_ok": True, "language_why": "Same mix."}
    assert verdicts["2"]["spoken_facts"] == ["arrives on 3 December"] and verdicts["2"]["language_ok"] is True
    asked = [json.dumps(b) for b in transport.bodies if "customer_words" in json.dumps(b)]
    assert any("salam\\nfin wslat commande?" in b for b in asked)  # earlier turns give the language
