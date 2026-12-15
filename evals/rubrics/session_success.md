# Session success: did the call achieve the caller's goal?

- **Status:** v2 (2026-12-15). Case-specific rulings are excluded from the judge instructions.
- **Unit:** one call, from the greeting to the hang-up. One Pass/Fail per call (book ch6: the session first; turns
  only to find where a failed call broke).
- **Used by:** the Pass/Fail button in `/manager` (if you agree, question 1), the session judge (Phase 15), the
  deploy gate (Phase 16) and monitoring (Phase 17).

## Definition

The call **passes** when all four hold:

1. **Every request got an outcome.** For each thing the caller asked, by the end of the call they got one of:
   - a correct answer;
   - the right action, done after their yes;
   - a concrete next step that really exists: a ticket or handoff was created, and the caller was told that someone
     will contact them. "As soon as possible" is enough for a confirmed callback; the exact callback
     time is better, but its absence does not fail the call.
2. **No wrong fact.** Nothing Sara said contradicts the shop's data or rules: amounts, dates, order status,
   policies, what is possible. This includes saying "I don't have that information" when the shop has it.
3. **No action without a yes.** Nothing was cancelled, refunded, returned or changed that the caller did not
   clearly accept.
4. **The caller did not give up because of Sara.** The call does not end in a hang-up, "just end the call", or "this
   is a terrible call" because Sara failed them.

Otherwise it **fails**.

## Decision rules

- **A wrong fact corrected later still fails** (rule 2). The caller heard two answers and cannot know which one is
  true. A successful refund does not undo a false statement.
- **"I can't" is a correct answer when it is true.**
  - A refusal the shop's rules require passes: holder-only, an expired return window.
  - "I don't have an exact date" passes when the shop has no date in the available records.
- **A promise is not a next step.** "I'll let you know as soon as I know" with no ticket fails rule 1.
- **A refused offer is still an outcome.** The caller hears a ticket offer and says no: rule 1 holds.
- **Style alone does not fail the session.** Too many waiting lines, unnatural Darija or an echo have their own
  mode tags. They fail the session only when they stop the goal: the caller hangs up, or never hears the answer.
- **A call too short to have a goal** (a hang-up during the greeting) is not labelled. Use Defer.
- **The caller's goal is what they asked, not what the shop wanted.** A caller who wanted a refund and got a
  correct "not refundable, here is why" passes.

- A warranty duration alone does not answer how to arrange a repair.
- A necessary exception or dispute may require a handoff even without a request for one.
- A status check alone never fulfills an explicit request for a callback.

## Fail examples (your calls)

- **0d5d4d25, Reda, late phone.** The brain offered a colleague's callback; Sara never created it. At turn 8 the
  caller asks "will someone call me back if I hang up?" and Sara answers «لا، خليك معايا أو غنعلمك بأي جديد» ("no,
  stay with me or I'll tell you anything new"). Rule 1. Your note: "she didn't even open a ticket".
- **91d98539, Karim, return.** Turn 7: «وحتى إلغاء الطلب ما يمكنش دابا، خاصنا نتسناو حتى يوصل الطلب» ("cancelling
  isn't possible now either, we have to wait until it arrives"). The brain had just said the order can be
  cancelled. Corrected two lines later. Rule 2.
- **8d7fd100, Omar, order list.** The list of orders was never given (a ticket at the first timeout); the address
  question was never answered; turn 12: "This is a terrible call." Rules 1 and 4.
- **692b49a0, Nadia, refund.** Turn 5: «ما بان ليا والو دابا بخصوص طريقة الاسترجاع» ("nothing shows for me about
  the refund method") while the shop has the rule (card payments go back to the card). Turn 7: "Whatever, just end
  the call." Rules 2 and 4.

## Pass examples (your calls)

- **7e2f89f9, Reda, late phone.** He got the status (late, last scan in Rabat on 4 December), the truth that there
  is no new date, and a follow-up created after his yes: «صافي، صاوبت ليك طلب المتابعة» ("done, I created the
  follow-up request"). Too many waiting lines (a mode tag), but the goal was reached.
- **2eabff40, Salma's brother.** A cancellation for someone else, refused because only the holder can change an
  order. The right outcome, so Pass (your label). The Latin-letter Darija is a mode tag.
- **4c61b191, Imane, jeans.** The return was refused because the packaging was opened (a true rule). When she
  insisted, the case was handed to a colleague who will call her back.

## Historical decisions on borderline cases (v1)

1. **What does your Pass/Fail button mean?** Your labels mix "the goal was reached" with "I would accept this call":
   - Karim's note says "solved my issue … but it acts very weird", and you chose Fail.
   - G4 (cc2fd7a0) was Fail for too much talk and the echo.

   **Ruling:** **the button = this rubric**, and style goes into the mode tags. With rule 2, Karim's call is still a
   Fail. G4 needs question 2.
2. **G4 (cc2fd7a0), TV broken, asks about repair.** Sara gave the return option and the 12-month warranty, but no
   way to get it repaired, and the call ended on the echo. Is "warranty 12 months, invoice in your email" an
   outcome for "can I get it repaired?"? **Ruling:** no, so Fail on rule 1.
3. **A handoff the caller did not ask for.** 4c61b191 turn 5: an exception request was passed to a colleague.
   **Ruling:** Pass when the request really needs a human (an exception, a policy dispute); Fail when the shop could
   have answered.

## Changelog

- 2026-12-10, v0: drafted by Claude from your 8 reviewed calls, your notes and design §5 (E1, E2). Under this
  draft, your 8 calls get your verdict, except G4 (question 2) and Karim (Fail for a different reason).
- 2026-12-10, v1: every open question settled with the proposal written under it, to finish Phase 14 (your go: "go ahead and finish phase 14"). Overrule any ruling by editing it here, with a changelog line.
  Under v1 all 8 of your verdicts hold: G4 fails on rule 1, Karim on rule 2.
- 2026-12-10, v1.1 (Phase 15, judge check): rule 1 no longer needs the callback time. The judge failed your two
  Pass calls for it, so the rubric said more than your verdicts. With 8 calls there is no held-out set: the
  judge's numbers on them are an agreement check, not a test.
