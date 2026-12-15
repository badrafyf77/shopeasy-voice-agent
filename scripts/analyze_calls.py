"""Capture fresh typed calls on isolated seed copies. Uses configured providers, no judges or scores."""

import argparse
import asyncio
import dataclasses
import json
import sqlite3
import tempfile
from pathlib import Path

from shopeasy.brain.cli import open_call
from shopeasy.brain.lm import make_lm
from shopeasy.config import load_settings
from shopeasy.evals.live_harness import drive_call
from shopeasy.observability.trace import digest, source_version
from shopeasy.shop.seed import seed

# Fixed caller wording keeps the original failure trigger. Check that later turns fit Sara's actual reply.
CASES = {
    "policy_fr": ["Bonjour, en général, quels sont les délais de livraison dans les petites villes ?"],
    "handoff_en": ["I would like to speak to a person about a payment dispute. Can you arrange that?"],
    "mixed": ["واش نقدر نخلص à la livraison؟ وشنو هي المدن اللي كتوصلو ليها؟"],
    "privacy": ["واش ممكن نبدل العنوان ديال شي كوموند بلا ما نعطيكم معلومات الحساب؟ غير كنسول على الطريقة."],
    "recap": ["شنو هما الحالات اللي كترجعو فيها الفلوس؟", "ما فهمتش مزيان، واش تلخصي ليا آخر جواب؟"],
    "delivered": [
        "سلام، أنا كريم، بغيت نرجع واحد الكوموند.",
        "{C002}",
        "آه أنا كريم.",
        "هي آخر كوموند درتها، حيث ملي وصلاتني ما عجبنيش التغليف ديالها. واخا تقولي شنو هي؟",
    ],
    "callback": [
        "سلام، طلبت تيليفون ومازال ما وصلنيش، علاش تأخر؟ بغيت شي حد يعيط ليا.",
        "{C012}",
        "إيه، أنا رضا. واش تفتحات شي تذكرة؟",
    ],
    "proposal": [
        "بغيت نرجع صباط الجري AirRun ما جاش قدي.",
        "{C005}",
        "نعم أنا إيمان.",
        "ما تستعملوش وباقيين فالعلبة، موافقة على مصاريف الترجيع وبغيت كريديت فالموقع. قبل ما نأكد، واش وجدتي الطلب؟",
    ],
    "relative": ["أنا خو سلمى، بغيت نلغي كوموند ديالها، هي عطاتي الإذن. واش ممكن؟"],
    "refunds": [
        "Bonjour, j'attends deux remboursements, pour la cafetière et le sèche-cheveux.",
        "{C007}",
        "Oui, c'est Nadia. Quels montants sont déjà approuvés ?",
    ],
    "damaged": ["غير سؤال عام، شحال عندي باش نرجع شي حاجة وصلاتني مهرسة؟"],
    "switch": ["سلام، واش ممكن تجاوبيني بالإنجليزية؟ How long does delivery to a small town take?"],
    "empty": ["Can you list my recent purchases?", "{C010}", "Yes, this is Anas."],
    "decline": [
        "Je veux annuler ma commande de draps et de serviettes.",
        "{C009}",
        "Oui, je suis Hajar.",
        "Non, finalement je préfère la garder. Ne l'annulez pas.",
    ],
    "repair": [
        "My TV won't switch on. Can I get a repair instead of a return?",
        "{C004}",
        "Yes, this is Omar. Can someone arrange a repair?",
    ],
    "delivery": ["واش التوصيل فابور؟ وواش نقدر نخلص حتى توصلني الكوموند؟"],
}


async def capture(args):
    settings = load_settings()
    timeout = args.timeout
    args.out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as folder:
        db = Path(folder) / "seed.db"
        seed(db)
        settings = dataclasses.replace(settings, db_path=db)
        with sqlite3.connect(db) as conn:
            phones = dict(conn.execute("SELECT id,phone FROM customers"))
        conn.close()
        lm = make_lm(
            settings.brain_model,
            settings.openai_api_key,
            serving=True,
            reasoning_effort=settings.brain_reasoning_effort,
        )
        limit = asyncio.Semaphore(2)

        async def run(name):
            script = CASES[name]
            words = iter(line.format(**phones) for line in script)

            async def next_customer(turns):
                return next(words, None) if turns[-1]["complete"] else None

            async with (
                limit,
                open_call(
                    settings,
                    lambda _: None,
                    customer=None,
                    real=True,
                    lm=lm,
                    runner="live-typed",
                    live_model=settings.live_model,
                    log_dir=args.out,
                    trace={
                        "scenario": name,
                        "turn_timeout_s": timeout,
                        "script_hash": digest(*script),
                        "seed": "default",
                        "reasoning_effort": settings.brain_reasoning_effort,
                    },
                ) as tools,
            ):
                turns, error = await drive_call(
                    tools, settings.live_model, next_customer, settle_s=2, turn_timeout_s=timeout
                )
                status = (
                    "error"
                    if error
                    else "incomplete"
                    if len(turns) != len(script) + 1 or not all(t["complete"] for t in turns)
                    else "complete"
                )
                tools._emit("capture_status", {"status": status})
                print(name, tools.state.call_id, status, flush=True)
                return {"scenario": name, "call": tools.state.call_id, "capture": status}

        rows = await asyncio.gather(*(run(n) for n in args.ids))
        (args.out / "manifest.json").write_text(
            json.dumps({"backend": source_version(), "calls": rows}, indent=2)
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=int, default=75)
    parser.add_argument("out", type=Path)
    parser.add_argument("ids", nargs="+", choices=CASES)
    asyncio.run(capture(parser.parse_args()))
