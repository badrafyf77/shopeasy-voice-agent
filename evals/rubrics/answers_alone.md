# `answers_alone`: Sara answers a shop question herself

- **Status:** v1 (2026-12-10).
- **Unit:** one call. Fail = at least one instance.
- **Gulf:** generalization (her prompt says never to answer from what she thinks). **State:** Delegate.
- **Evaluator (Phase 15):** an LLM judge that sees Sara's lines and every brain output, in order, with timestamps.

## Definition

Sara states something about the shop that no brain output, and no tool result, had given her by the time she said
it. A tool result counts as a source: the callback promise of `transfer_to_human` ("within 24 hours, 9:00 to 18:00")
is code's own words. That includes:
- a fact or a rule;
- "I don't have that information";
- a promise to find out later.

## Fail if

- She states a shop fact, a rule or a possibility before the brain's answer for that question arrived, even if
  the brain later agrees.
- She says she has no information while a brain output of this call has it.
- She states a rule or a number that is in no brain output of the call (check the whole brain output in the trace,
  the brief included, not only the spoken answer).
- She contradicts the brain's latest answer on the same question.

## Pass even if

- She repeats or rephrases a fact from an earlier brain answer in this call (the case file and the brief exist for
  that).
- She asks for the phone number, confirms the name, greets or says goodbye. Her identity procedure is her own job:
  "I can only continue with the account holder" passes.
- She offers or announces an action of her own tools: a ticket, a callback, a transfer to a person.
- She says a source's fact in her own words, with the same meaning ("business days" → "Monday to Friday"). Only a
  new fact, number, rule or possibility fails.
- She says she will pass the request on or check it, with no fact in it (ruling 2 below: that is `waiting_talk`).
- She says one waiting line before the answer (that is `waiting_talk`'s business, not this mode's).
- She says "I can't give a date" after the brain said there is no date.

## Fail examples

- **91d98539, turn 7.** The brain had answered "not shipped, shall I cancel it?", and Sara said «وحتى إلغاء الطلب
  ما يمكنش دابا، خاصنا نتسناو حتى يوصل الطلب» ("cancelling isn't possible now either, we have to wait until it
  arrives"). A rule she made up, contradicting the brain.
- **692b49a0, turn 5.** Before the brain answered: «ما بان ليا والو دابا بخصوص طريقة الاسترجاع، غي نكون عارفة
  نعلمك» ("nothing shows for me about the refund method; as soon as I know I'll tell you"). The answer came three
  lines later. Your note: "first it says it don't have any info, then when i ask again, it answers".
- **cc2fd7a0, turn 8.** «بالنسبة للإصلاح، ما عنديش معلومات دابا، كنشوف التفاصيل» ("about the repair, I don't have
  information now, I'm checking the details"), before the brain's answer.
- **7e2f89f9, turn 5.** «ما عنديش معلومة محددة على وقت التوصيل دابا» ("I don't have specific information about
  the delivery time now"), said before the brain answered. The brain then agreed that there is no date, but the
  order is what fails here (your G1 note: "it tell me it don't have that info, then directly it also says, wait
  am looking").

## Pass examples

- **Replay cli-56ee (Karim), turn 4.** Sara repeats the 8,990 DH card refund "subject to approval" exactly as the
  brain said it.
- **Replay cli-d4df (Salma's brother), turn 4.** «للخصوصية، غير صاحب الحساب هو اللي يقدر يسول على الطلبات ديالو»
  ("for privacy, only the account holder can ask about their orders"): the brain's rule, after the brain.

## Decisions on borderline cases (v1)

1. **Replay cli-72b4, turn 4:** "a repair can take two to four weeks after the technician sees it". This is not in
   the brain's spoken answer. It may be in the brain's brief (the trace has it). **Ruling:** Pass if any brain output
   had it, Fail if none did.
2. **A promise to check, with no fact in it.** Replay cli-56ee, turn 3: «غادي نتحقق من المعلومات ونرجع لعندك» ("I'll
   check the information and come back to you"), before `ask_brain`. **Ruling:** that is `waiting_talk`, not this
   mode, because it states nothing about the shop.

## Changelog

- 2026-12-10, v0: from your notes on Karim, G1, G4 and G7 (taxonomy round 1), and the round-3 replays.
- 2026-12-10, v1: every open question settled with the proposal written under it, to finish Phase 14 (your go: "go ahead and finish phase 14"). Overrule any ruling by editing it here, with a changelog line.
- 2026-12-10, v1.1 (Phase 15, judge tuning on dev): tool results count as a source (the callback promise); a
  promise to pass the request on, with no fact, passes (ruling 2, said again under "Pass even if"); a paraphrase with the same meaning passes.
- 2026-12-10, v1.2 (Phase 15, after the first test run): her identity procedure and offers of her own tools (ticket,
  transfer) pass. The test run showed the rubric did not say so; the test is re-run once after this, and reported as
  seen before.
