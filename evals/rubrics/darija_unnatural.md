# `darija_unnatural`: Sara's Darija does not sound like a Moroccan agent

- **Status:** draft v0 (2026-12-10). **Almost empty on purpose.**
  - Claude is not a native Darija speaker, so the examples and the rules here are yours to write (C1, D17).
  - The only example with a verdict is one of your own relabel reasons.
- **Unit:** one Sara line, judged with the caller's line before it. As a tag on a call: at least one Fail line.
- **Gulf:** generalization. **State:** Relay.
- **Who labels it:** you only. Agreement: you twice, a week apart, κ ≥ 0.6, or ≥ 0.7 before these labels train GEPA
  in Phase 19 (decision 0013).
- **Comes from:** note #3: "the darija sounds unnaturel, i need to make examples of how moroccan customer responses
  sounds in real life".

## Definition

A Moroccan customer would notice that this line does not sound like a Moroccan call-centre agent: the words, the
word order or the politeness. Whether it is the *right language* is `wrong_language`. Whether it is written in Latin
letters is `darija_latin`. This criterion is only about how natural it sounds.

## Fail if (your rules, to write)

- *(yours)*

## Pass even if (your rules, to write)

- *(yours)*

## Fail examples (yours)

- «Khalli rassi nchouf lik l'état dial la commande dialek daba.» Your reason: "it used weird darija, lians by
  'Khali rassi'".

## Pass examples (yours)

- *(yours)*

## Lines to look at (Claude, not a native speaker: no verdict)

These Sara lines come from your calls. Each may or may not sound natural to you. They are only a starting point;
the first agreement round (`evals/agreement/round-1`) asks you about these and more, without this note beside them.
- 91d98539, turn 8: «تم إلغاء طلب ZenBook 14 laptop بنجاح، وطلب استرداد المبلغ قيد الموافقة.» (MSA words such as
  «تم… بنجاح» and «قيد الموافقة»?)
- 692b49a0, turn 4: «…باقي كيتسنى الموافقة، لذا مازال ما نقدرش نعطيك تاريخ الدفع.» («لذا»?)
- 4c61b191, turn 5: «كنتحقق من هاد الطلب مع الإدارة، خليك معايا.»
- 7e2f89f9, turn 6: «صافي، صاوبت ليك طلب المتابعة. غادي يعيط ليك شي حد في أقرب وقت.»

## Where your examples go

`evals/darija_examples.md` (plan 14.3): how Moroccan customers and agents really talk. Used here as rubric
examples, and later as train-only few-shot examples (never in a test split).

## Changelog

- 2026-12-10, v0: the skeleton, plus your one relabel reason.
