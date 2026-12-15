"""One LLM judge per judged mode (plan 15.5, EVALS-DESIGN §6): one criterion, the rubric's own rules as its
instructions, few-shot from the train split only, reasoning then a Pass/Fail answer.

The instructions are the rubric's rule sections (Definition, Fail if, Pass even if, Decision rules, Decisions);
its example sections and changelog are left out, because their quotes come from calls in the dev and test splits.
Calls a rule section quotes go to train (`quoted`), so no test call is in the prompt.
"""

from __future__ import annotations

import json
import re
import time

import dspy

from shopeasy.config.settings import REPO_ROOT

RUBRICS = REPO_ROOT / "evals" / "rubrics"
RULES = ("definition", "fail if", "pass even if", "decision rules", "decisions on borderline")
ID = re.compile(r"\b(cli-[0-9a-f]{4}|[0-9a-f]{8}|i\d\d)\b")


def rules(mode: str) -> str:
    """The rubric's rule sections, as the judge's instructions."""
    parts = re.split(r"^## ", (RUBRICS / f"{mode}.md").read_text(), flags=re.M)
    return "\n\n".join("## " + p.strip() for p in parts[1:] if p.lower().startswith(RULES))


def quoted(mode: str) -> set[str]:
    """Ids the rule sections quote (call ids, short replay ids, item ids): those items must be in train."""
    return set(ID.findall(rules(mode)))


class Verdict(dspy.Signature):
    """(replaced by the rubric)"""

    examples: str = dspy.InputField(desc="Labelled examples of this criterion from the same shop")
    item: str = dspy.InputField(desc="What to judge")
    reasoning: str = dspy.OutputField(
        desc="Short: the rubric rule that decides, and the words that trigger it"
    )
    fail: bool = dspy.OutputField(desc="True if the item fails the criterion, False if it passes")


def make(mode: str, task: str) -> dspy.Module:
    head = (f"You judge one criterion, `{mode}`, for ShopEasy, a Moroccan online shop whose voice assistant is "
            f"Sara (she talks to callers) and whose 'brain' looks things up for her. {task}\n"
            "Judge only this criterion, by the rubric below. Other problems in the item do not count.\n\n")  # fmt: skip
    return dspy.Predict(
        Verdict.with_instructions(head + rules(mode))
    )  # reasoning is a field: the model's own may be hidden


def shots(train: list[dict], k: int | None = None) -> str:
    """Train items as text, Fails and Passes alternated; `k` keeps the prompt short for whole calls."""
    fails, passes = [i for i in train if i["label"]], [i for i in train if not i["label"]]
    if k == 0:
        return "(none)"
    mixed = [x for pair in zip(fails, passes, strict=False) for x in pair]
    mixed += fails[len(mixed) // 2 :] + passes[len(mixed) // 2 :]
    out = []
    for n, i in enumerate(mixed[:k] if k else mixed, 1):
        why = f"\nWhy: {i['why']}" if i.get("why") else ""
        out.append(f"### Example {n}: {'FAIL' if i['label'] else 'PASS'}\n{i['text']}{why}")
    return "\n\n".join(out) or "(none)"


async def judge(module: dspy.Module, lm: dspy.LM, examples: str, item: dict) -> dict:
    with dspy.context(lm=lm, adapter=dspy.ChatAdapter()):  # one adapter everywhere (book B16)
        p = await module.acall(examples=examples, item=item["text"])
    return {"id": item["id"], "label": item["label"], "fail": bool(p.fail), "why": str(p.reasoning)}


def batch(
    module: dspy.Module, model: str, api_key: str, examples: str, items: list[dict]
) -> tuple[list[dict], float]:
    """`judge` on many items through OpenAI's Batch API (plan 16.7, ch12: half the price, answers within 24 h,
    usually minutes). Same prompt as `judge`: the ChatAdapter renders it and parses the answer. Returns the rows
    and the estimated cost; an answer that cannot be parsed gets `fail` None (the caller judges it again)."""
    from dspy.clients.model_metadata import model_info
    from openai import OpenAI

    adapter, name = dspy.ChatAdapter(), model.removeprefix("openai/")
    lines = []
    for n, item in enumerate(items):
        p = adapter.format(module.signature, demos=[], inputs={"examples": examples, "item": item["text"]})
        messages = [{"role": "system", "content": p.system}] + [
            {"role": m.role, "content": m.text} for m in p.messages
        ]
        lines.append({"custom_id": str(n), "method": "POST", "url": "/v1/chat/completions",
                      "body": {"model": name, "messages": messages, "temperature": 1.0,
                               "max_completion_tokens": 16000}})  # fmt: skip
    client = OpenAI(api_key=api_key)
    upload = client.files.create(
        file=("judge.jsonl", "\n".join(map(json.dumps, lines)).encode()), purpose="batch"
    )
    job = client.batches.create(
        input_file_id=upload.id, endpoint="/v1/chat/completions", completion_window="24h"
    )
    while job.status not in ("completed", "failed", "expired", "cancelled"):
        time.sleep(15)
        job = client.batches.retrieve(job.id)
    if job.status != "completed" or not job.output_file_id:
        raise RuntimeError(f"batch {job.id} {job.status}: {job.errors}")
    answers = {}
    for line in client.files.content(job.output_file_id).text.splitlines():
        r = json.loads(line)
        answers[r["custom_id"]] = (r.get("response") or {}).get("body") or {}
    price, tokens_in, tokens_out = model_info("openai", name), 0, 0
    rows = []
    for n, item in enumerate(items):
        body = answers.get(str(n), {})
        tokens_in += body.get("usage", {}).get("prompt_tokens", 0)
        tokens_out += body.get("usage", {}).get("completion_tokens", 0)
        try:
            v = adapter.parse(module.signature, body["choices"][0]["message"]["content"])
            fail, why = bool(v["fail"]), str(v["reasoning"])
        except Exception as e:  # noqa: BLE001 - a missing or broken answer is judged again by the caller
            fail, why = None, f"batch answer unusable: {e}"
        rows.append({"id": item["id"], "label": item["label"], "fail": fail, "why": why})
    cost = tokens_in * (price.get("input_cost_per_token_batches") or 0) + tokens_out * (
        price.get("output_cost_per_token_batches") or 0
    )
    return rows, cost
