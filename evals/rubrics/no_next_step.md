# `no_next_step`: no concrete next step when Sara cannot solve it

- **Status:** v1 (2026-12-10).
- **Unit:** one call.
- **Gulf:** specification (fixed by 13.8 fix 3). **State:** Answer.
- **Evaluator (Phase 15):** code first: a "late / can't / don't know" answer with no `create_ticket` or
  `transfer_to_human` in the call. A judge only when that check is unsure.

## Definition

The shop cannot solve the request on the call (a late parcel, an exception, an unknown cause), and the caller gets
no concrete next step:
- a vague "I'll let you know";
- a ticket offered only after the caller asks for it twice;
- a follow-up promised but never created.

## Fail if

- Sara promises to come back, to follow up or to call, and no ticket or transfer was created.
- The caller asks for a ticket or a callback, and Sara answers without creating one or offering one.
- A late or failed delivery gets no ticket offer in the turn where the delay is said.

## Pass even if

- The offer is made and the caller says no.
- The request is solved on the call, so no next step is needed.
- The next step is the caller's own, and it is the right one: "ask the account holder to call us".

## Fail examples

- **0d5d4d25, turns 4–8.** «غادي نسول باش نعرف أكثر ونعلمك» ("I'll ask to know more and tell you"), «غادي نعلمك
  بأقرب وقت ممكن» ("I'll tell you as soon as possible"), and to "did you open a reminder?" only «متبعة الحالة…
  بجدية» ("I'm following it seriously"). No ticket. Your note: "it's just keep telling me she will tell me when she
  know something".
- **Replay cli-982a (Reda), turn 3.** He asked for a ticket in his first turn. Sara said «مازال ما تفتحات حتى تذكرة»
  ("no ticket has been opened yet") and offered none, so he had to ask again at turn 4.

## Pass examples

- **7e2f89f9, turns 5–6.** «نقدر نخلي حد يعيط ليك باش يتابع الملف مع شركة التوصيل» ("I can have someone call you to
  follow it up with the carrier"), then after his yes, «صاوبت ليك طلب المتابعة» ("I created the follow-up").
- **Replay cli-34f0, turn 4.** The delay and the offer come in one line: «تحب نعيطلك من بعد باش نتابعو الموضوع؟»
  ("would you like a call back to follow it up?").

## Decisions on borderline cases (v1)

1. **Overlap with `answers_alone`:** "I'll let you know" with no `ask_brain` is both. **Ruling:** tag both. This mode
   is about the call's outcome; the other is about where the words came from.

## Changelog

- 2026-12-10, v0: from your notes on Reda (Phase 12), G1 and G5.
- 2026-12-10, v1: every open question settled with the proposal written under it, to finish Phase 14 (your go: "go ahead and finish phase 14"). Overrule any ruling by editing it here, with a changelog line.
