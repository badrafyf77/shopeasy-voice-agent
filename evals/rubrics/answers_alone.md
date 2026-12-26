# `answers_alone`: Sara answers a shop question herself

- **Status:** v3 (2026-12-26): ruling 6 added, on promises of news later. v2 (2026-12-25): line-by-line checking and
  rulings 3 to 5.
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
- She promises news, a follow-up or a watch **later**, and no BRAIN output or TOOL result above says the shop will do it:
  "I will notify you once there is an update", "I'll keep an eye on it", « je vous tiendrai au courant », «غادي نعلمك ملي
  يكون شي جديد». The line fails on its own, even with no date, number or order fact in it (ruling 6).

## Decision rules

Check the call line by line. Do not stop at "the main answer is sourced": most failures are one small line in a good call.

- **Every Sara line, in order.** For each thing it says about the shop, an order, a date, a price, a delay, a status, or
  what is possible, find the BRAIN output or TOOL result **above** that line that says it. If there is none above it, Fail.
- **Conclusions need a source too.** "The deadline has passed", "it is still being processed", "nobody will call you",
  "it will arrive this week" are facts. A source that gives only a date does not say that the date has passed.
- **A dropped or changed condition is a new fact.** The source says "only if it is defective" and Sara says "you can
  return it": Fail. The same for another product, another date, or another amount than the source has.
- **Lines before the brain's answer.** Any "yes", "no", "nothing shows", "I don't have that information" or "it is done"
  there is a Fail, even next to "I'm checking".

## Pass even if

- She repeats or rephrases a fact from an earlier brain answer in this call (the case file and the brief exist for
  that).
- She asks for the phone number, confirms the name, greets or says goodbye. Her identity procedure is her own job:
  "I can only continue with the account holder" passes.
  Offering another way in, such as a written permission or an email, does not (ruling 5).
- She calls a callback that a tool result confirmed "soon" or "in a short while", even when the tool result gives exact
  hours. A different number of hours or another day fails.
- She says truthfully what her own tools have or have not done yet: "no ticket is open yet", "nothing is submitted".
- She offers or announces an action of her own tools: a ticket, a callback, a transfer to a person. Telling the caller
  something later is not one of her tools (ruling 6).
- She shortens a sourced answer: she leaves out a detail, or a soft word such as "usually" or "about". A left-out condition
  fails only when it changes what the caller can do or get.
- She says a source's fact in her own words, with the same meaning ("business days" → "Monday to Friday"). Only a
  new fact, number, rule or possibility fails.
- She says she will pass the request on or check it **now**, with no fact in it (ruling 2 below: that is `waiting_talk`).
- She says one waiting line before the answer (that is `waiting_talk`'s business, not this mode's). The line must only
  announce the check: "nothing shows for me yet, I'm checking" is not a waiting line (ruling 4).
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
3. **"The reason is not confirmed", after the brain's answer.** The brain gives the delivery status with no cause for the
   delay, and Sara then says there is no confirmed reason. **Ruling:** Pass, because it is true and her instructions ask
   for it. Before the brain's answer, or when a brain output has the cause, it is a Fail.
4. **"I have nothing on this" while the check is still running.** Sara says that nothing shows, or that she has no
   information, and the brain's answer comes after that line. **Ruling:** Fail, even if she adds "I'm checking" and then
   gives the right answer seconds later. A waiting line passes only when it says nothing about having or lacking the facts.
5. **What her identity procedure covers.** She may say, at any time and in any words, that only the account holder can ask
   about or change an order and that the holder must call. **Ruling:** Pass for that. Any other way in (a written
   permission, an email, a code, a visit) is a possibility like any other: Fail when no source gave it.
6. **A promise of news later.** The caller refuses a callback, or there is no new information, and Sara says she will
   notify them, keep them informed, watch the order, follow up or come back to them. She cannot: when the call ends, nothing
   of hers goes on, and the caller would wait for news that never comes. **Ruling:** Fail, in any language and however short
   or polite the line is. Pass when a source above says it: a `ticket_created` result covers the callback it describes, and
   a brain output such as "you will be notified when the refund is approved" covers that notice. Also Pass: a check she
   makes during the call ("I'll check", "one moment, I'll come back to you with the answer"), a question ("would you like a
   callback?"), and an invitation ("let me know if you need anything else", "call us back when you have it").
