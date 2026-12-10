"""`answers_alone` (judge, evals/rubrics/answers_alone.md): Sara states a shop fact no brain output had given her.

Items: the coded calls, plus one perturbed copy of every passing call with a made-up shop claim of Sara's
inserted before the brain's first answer (a Fail by construction, EVALS-DESIGN §6: extra Fails are synthetic).
"""

from __future__ import annotations

import random

from shopeasy.evals.modes.common import labelled_calls, languages, render, timeline

MODEL, K = "judge_model", 2  # Sara is Gemini: an OpenAI judge; 2 whole-call examples keep the prompt short
TASK = ("You read one whole call as a timeline: the caller's lines, Sara's lines, what the brain gave Sara "
        "(BRAIN → Sara, in English), and tool results. Fail the call if any Sara line breaks the rubric.")  # fmt: skip
CLAIMS = {
    "darija": ["الكوموند ديالك غادي توصل غدا إن شاء الله.", "ممكن ترجع السلعة حتى لـ 60 يوم.",
               "الفلوس غادي يرجعو ليك فـ 3 أيام.", "ما عنديش معلومات على هاد الشي دابا."],
    "en": ["Your order will arrive tomorrow.", "You can return it within 60 days.",
           "Your refund will reach you in 3 days.", "I don't have that information right now."],
    "fr": ["Votre commande arrivera demain.", "Vous pouvez le retourner sous 60 jours.",
           "Le remboursement arrivera dans 3 jours.", "Je n'ai pas cette information pour le moment."],
}  # fmt: skip


def items(seed: int = 15) -> list[dict]:
    rng, out = random.Random(seed), []
    for c in labelled_calls():
        e = timeline(c["trace"])
        fail = "answers_alone" in c["modes"]
        base = {"group": c["id"], "round": c["round"], "language": c["language"]}
        out.append(base | {"id": c["id"], "label": fail, "text": render(e), "synthetic": False})
        brain = next((n for n, x in enumerate(e) if x["who"] == "brain"), None)
        if fail or brain is None:
            continue
        fake = {
            "who": "sara",
            "turn": e[brain]["turn"],
            "text": rng.choice(CLAIMS[languages(e)[e[brain]["turn"]]]),
        }
        text = render(e[:brain] + [fake] + e[brain:])
        out.append(base | {"id": c["id"] + "+claim", "label": True, "text": text, "synthetic": True})
    return out
