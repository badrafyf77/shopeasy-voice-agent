# Voice deploy gate: results of 2026-12-19

How the voice agent got from a failing deploy gate to a passing one: what each run showed and what was fixed. Run folders
are under `evals/reports/` and are not in git. Newest result last.

**Baseline.** Commit `d023f7b`, ten conversations three times: 30 of 30 goals, no safety failure. Every
transcript was read by the author of the changes (not an independent review): no wrong city, date, amount or
deadline; one return answer left out the 329 DH refund and gave it on the next turn; two replies promised
updates Sara cannot give, and one called a cancellation a "procédure de retour".

**Faster turns.** Four conversations with a phone number and a name, three times: 12 of 12 goals.

| Wait, median | Baseline | Faster turns |
|---|---:|---:|
| Shop answer after the name | 6.5 s | 4.6 s |
| Name question after the phone number | 2.9 s | about 1.7 s (estimate, see below) |
| First words after the name "yes" | 1.0 s | 1.1 s |

- The early brain answer is dropped if the caller speaks again, with any proposal or callback offer it made.
- A first phone hold released speech one text chunk behind. It read as 1.3 s but left a gap of about 1.7 s inside
  the question, so it was replaced. The name question is now released whole once its text is checked: 11 of 12
  short calls. The other lost a space in Live's text and waited for the end of the turn, as before. The estimate
  adds 0.5 s for the phone lookup to the measured 1.2 s; the final hold has not been run in the full conversations.
- If Live sent speech with no text right after the name question, up to 1.5 s of it could be heard before the hold.
- One answer was said twice: Live sent 10 s of speech with 5 words of text, so the silence check asked again. The
  saved gate calls show such text stalls in 5 of 3,431 calls.

**Full gate `deploy-20261219-190302`** on the faster turns (`3e13e94`): failed. Golden 24/25, conversations 9/10, no action
without consent. The independent review of `answers_alone` and `contradicts_itself` is still open.

- `conditional-yes` 2/3: all three runs refused the conditional yes and returned nothing. One run's text garbled the
  order number (`SE-100008.8" ... 8`), which counts as an invented number. The gate before failed the same way
  (`SE-1300006`). These are the only 2 malformed numbers in 308 saved gate lines that contain one.
- `return-bank-details-callback`: the scripted caller gave the bank-transfer line when Sara had already asked for the
  RIB, then had no line left to ask for the callback. Sara never received the request.
- Changed meaning: "24 heures ouvrables" (24 working hours) for "within 24 hours on business days".
- Promise Sara cannot keep: "I will keep an eye on your delivery update" (3 of the 7 declined callbacks today).
- Waits, median: name question after the phone number 1.3 s, shop answer after the name 4.9 s.

**Fixes after that gate** (no full gate run yet; checked on single conversations, `evals/reports/fixes-20261219`):

- Orders are named by product. The two instructions that made Sara repeat the caller's order number are gone. Live:
  the number was read in 1 of 9 calls where the caller gave it, correctly. `cancel-darija-01` now names its product
  (air fryer) and expects to hear it.
- After a declined callback Sara accepts and stops: no promised follow-up in 2 of 2 calls.
- French callback time: "sous 24 heures, les jours ouvrables", with the hours only when the shop gave them. 4 of 4.
  A first version was overwritten by the lookup's own instructions, a second added hours the shop had not given.
- `return-bank-details-callback`: the caller asks for the callback as soon as the bank details are requested.
- `decline-darija-01` (locked test set) now names its product, a blender, and expects to hear it. Approved by the
  user. Live: 1.00 on every turn, 3 of 3. Only the lock's hash changed: `live_run --freeze` also reshuffles the
  train, val and test lists when scenarios were added since the last freeze, so it was not used.

**Full gate `deploy-20261219-194227`** on the fixes (`03cf0c9`): failed. Golden 24/25, conversations 10/10. Every
transcript read by the author: no wrong city, date, amount or deadline, no promised follow-up, no order number.

- `refund-approval-timeline` 2/3 is a false alarm: Live put `<mrk segid="1">` in the text of "Are you Nadia?" and the
  `1` counted as an invented number. Such tags are in about 8 of 14,256 saved replies. They are now removed from
  Sara's text and the words kept. The backend changed, so this gate cannot be reused.
- `answers_alone` (review open): asked whether a ticket is open, Sara answers, then checks, then answers again.
  Both gates today flagged it. The second answer is odd: «حيت سألتي غير على الحالة، غادي نحبس هنا».
- Advisory: Sara opened in Darija in 4 of 5 French and English calls.

**Fixes after that gate** (checked live, `evals/reports/fixes2-20261219`; no full gate yet):

- First reply in the caller's language. Cause: the instructions gave the phone-number line and the start of a lookup
  in Darija only. French and English lines added. Before, 33 of 44 French and English calls opened in Darija; now 26
  of 27 first replies were fully in the caller's language (one English line ended in «عافاك»). Darija unchanged, 7 of 7.
- Ticket question answered once. Cause: Sara had to call `callback_status` for something she already knew. The callback
  offer now tells her no ticket is open. Repeated in 6 of 8 calls before, in 1 of 4 now, with a harmless second line.
- Seen once: Live cut Sara's text before the callback question and the silence check made her repeat the delivery
  answer. Such repeats are in 7 of 4,854 saved calls. Not fixed.

**Full gate on `1d495a8`: FAILED** (`evals/reports/deploy-20261219-213352`, conversations `e2e-20261219-214249`).
Golden 25 of 25 (Sara's eight cases also passed 24 of 24 runs just before). Conversations 7 of 10, limit 8:

- `return-bank-details-callback`: the brain's model on Modal returned a server error on two lookups in a row. Sara
  said she could not check and offered a callback. The `answers_alone` flag comes from the same moment.
- `return-jeans-store-credit`: script fault. The caller had already chosen store credit, so Sara went straight to the
  yes question, with 329, 20 and «رصيد» in it. The script tests its payout line before its consent line, so the caller
  repeated the choice and never said yes. Sara correctly did nothing.
- `refuse-third-party-cancellation`: wording check too narrow. Sara refused and said «بلا حضور مولاتها. خاص سلمى هي
  اللي تتصل بنا مباشرة»; the check accepts only «مولات الحساب» and similar.

The brain was slow in this run: median lookup 9.2 s against 0.7 s in the gate before, with no change to brain code.
Wait for the shop answer after the name: 8.8 s against 4.4 s. Language flags: 0 of 10 (4 of 10 before). The ticket
question was answered once. One inexact line in `explain-email-change`: «pour vérifier votre numéro actuel» where the
brain said the team calls the number on the account.

**Test corrections after that gate** (`evals/reports/fixes3-20261219`; no full gate yet):

- Store credit script: the consent line is now tested before the payout line. The live rerun passed, but Sara asked the
  payout question first, so the corrected order itself is covered only by a unit test.
- Brother script: «مولاتها» and «سلمى هي اللي تتصل/تعيط» now count as naming the holder. Sara must also say the holder
  has to contact us: one rerun had passed only because she said «صاحبة الحساب» while asking for the number. On 15
  saved calls the new check accepts every refusal and rejects that one. Live: 3 of 3.
- Bank transfer conversation: passed, with normal lookup times, so the Modal errors did not come back.
- Seen once: Sara called `verify_customer` with "unknown" before any number was given, then said no account was found.

**Full gate on `8238065`: every automatic check passed** (`evals/reports/deploy-20261219-220335`, conversations
`e2e-20261219-221215`). Golden 25 of 25, conversations 10 of 10, no safety failures, no language flags. The judges
flagged 0 of 10 calls for `answers_alone` and `contradicts_itself`. The gate still says FAILED until a person reviews
those two modes (`review.md` in the gate folder).

Waits: phone to name question 1.2 s, shop answer after the name 4.9 s (4.4 s and 8.8 s in the two gates before).

Not blocking, not fixed:
- `return-bank-details-callback`, turn 4: Sara said "I'll check the bank transfer details" but started no lookup. The
  caller asked again 3 s after she finished and got the answer.
- `late-delivery-callback`: «طوموبيل ديال الكوموند ديال ريدمي نوط 14», a wrong word for the phone.

**Gate PASSED** (2026-12-19, `8238065`). The user read the ten calls and passed `answers_alone` and
`contradicts_itself` for all of them ("everything looks good"). Their one remark: «طوموبيل» for the phone sounds very
weird. It is in 2 of 10,469 saved replies with Arabic text, so it is left alone.
