# Session success: did the call achieve the caller's goal?

- **Status:** v4 (2026-12-25). Case-specific rulings are excluded from the judge instructions.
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
- **Compare Sara's words with the source, line by line.** The product, amount, day, window and next step she says must be the
  ones in the brain output or tool result. Translate the product names: a vacuum cleaner that becomes a washing machine is
  a wrong fact, and a caller who says no because of it got no outcome.
  A clumsy, loose or misheard name for the right product passes when the caller goes on normally: that is a language
  problem, not a wrong fact.
- **The brain can be wrong too.** When the dates or numbers in the call do not fit each other, such as a "14-day window" that
  closed 7 days after the delivery, the caller heard a wrong fact, even if Sara repeated the brain exactly.
- **"I have no information" needs a look first.** When no brain output or tool result says that the information is missing,
  rule 2 fails, even if a ticket is created afterwards.
- **"Call us again" or "I can't arrange a call" is a wrong fact** when a TOOL line shows a ticket or a callback.
- **"I can't" is a correct answer when it is true.**
  - A refusal the shop's rules require passes: holder-only, an expired return window.
  - "I don't have an exact date" passes when the shop has no date in the available records.
- **List every request first.** Go through the caller's lines and list each question and request, the first line included.
  Each one needs its own outcome. A question asked at the start and never answered fails rule 1, even when the caller does
  not repeat it, accepts something else, or the call ends politely.
  When the caller corrects or clarifies a request, judge the request as clarified, not the first wording.
- **"I can't confirm" is not an answer.** When the caller asks for a rule or a fact and only hears that it cannot be
  confirmed or could not be looked up, with no ticket, rule 1 fails, even if the brain said the same. "The shop does not
  state it" or "there is no date yet" is an answer.
- **A denial needs a source.** "There is no tracking", "nobody else can do it", "that is not possible" is a wrong fact when
  no brain output or tool result of the call says so. The shop may well have it.
- **A question about an order's status** is answered by where the order is (pending, packed, shipped, delivered, late). The
  state of a cancellation or return being prepared does not answer it.
- **The last caller line counts.** If the call ends on a caller question or request with no reply, or on a reply that is
  only "I'll check", rule 1 fails.
- **A promise is not a next step.** "I'll let you know as soon as I know" with no ticket fails rule 1.
- **A callback exists only if a TOOL line shows it.** When Sara says that someone will call, find the TOOL line with a ticket
  or a handoff. Without one the promise is empty and rule 1 fails, however exact the hours she gives. The same for "it is
  cancelled" or "it is submitted": a TOOL line must show it was done.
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
