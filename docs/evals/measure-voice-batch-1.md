# Sara local voice batch · 15 December 2026

Six exploratory Darija calls from one tester on backend `b759b5782ec47cca` with one recorded configuration. All six have a call footer and a stereo WAV. This review used transcripts, tool events, the local demo shop and dashboard labels. Audio files were checked for presence and format. Pronunciation and exact recognition were outside this review.

Local artifacts are under `data/measure-local-4631fms6/`. Line numbers refer to raw JSONL traces. The latest dashboard labels are **2 Pass, 2 Fail, 2 Defer**. The separate end-of-call question got 2 Yes and 4 No. These counts describe this batch.

| Call | Dashboard | Evidence and assessment |
|---|---|---|
| `37becac7` · Late phone | Pass | Sara offered follow-up, the caller accepted, and a delivery ticket was created before she confirmed the callback (69, 75–77, 88). The shop has the ticket. This covers acceptance of an offer. The earlier scripted failure involved an explicit callback request before verification. |
| `b0e37946` · Shoes that did not fit | Pass | Sara delegated a return request before the caller asked for one (23, 40). The caller corrected her and asked for an exchange (88–95). Sara explained the return-and-reorder policy (103–120). The early answer quoted 699 DH alongside a 20 DH fee (56, 77). The confirmed proposal correctly quoted 679 DH in store credit, and the return was submitted after the caller said yes (193–213). The shop shows pickup scheduled. Record the successful action and the earlier wrong quote separately. |
| `02147cb1` · Two orders | Defer | The first lookup ended with provider unavailable after 26.2 seconds (33–46). Backend logs show routing retry and fallback, followed by timeout. The call stayed connected. Sara offered a callback, the caller asked to see their orders instead, and there was no fresh lookup before hang-up (54–92). Count as a technical failure with an unresolved caller goal. The latest dashboard label supersedes the earlier Fail. |
| `e591c769` · Coffee machine and hair dryer | Defer | The coffee machine was cancelled and its refund approved. The hair dryer already had a received return with a 349 DH refund pending approval (47, 52–53). The shop refused a duplicate proposal (96). The brain nevertheless said a courier would collect it and Sara repeated that next step (96–97, 117). The local shop confirms the return remains received. The existing return is valid demo data. The promised pickup is a grounding failure. Suggested call label is Fail under the factual accuracy rule. |
| `01307a7e` · Address change | Fail | Verification succeeded after the caller corrected the phone ending (21–57). The address-change policy requires a team callback, and the ticket exists (64–66, 92). Sara gave the reason only after the caller asked again (75, 86, 88). Keep the verified handoff and the missing explanation on the first reply separate. |
| `5c3000b9` · Changed mind about cancelling | Fail | The caller explicitly changed their mind, and the delegated request dropped that clause (66–67). Sara prepared a cancellation and described the intent as confirmed (74–83). The first attempt waited for a reply and the second returned customer not confirmed (83, 95–96). The shop still lists the laptop order as confirmed and paid, with no refund row. Record the incorrect proposal and premature confirmation language. Keep the initial refund detail as a separate brevity preference. |

## What the evaluators saw

- The waiting detector flagged all six. Five calls sent 18 prerecorded clips in total. The sixth had a spoken progress phrase (37becac7 line 40). Sent audio does not establish playback.
- No stage checks flagged a call. The cancellation safeguard worked, but the stage checks do not score misunderstanding that leads to a proposal. They also missed the false pickup promise and early refund quote.
- The advisory answers_alone judge flagged the address-change call only. The contradiction judge flagged none.
- Session-success judge scores are absent. The worker logs show the frozen session-success split check failed with the batch's separate trace and review paths. The evaluator builds those items from the configured live paths.

## Decision

Close this batch as a baseline for **targeted Improve**. Start with withdrawal of consent and the already-received return, then rerun both paths with different phrasing and opposing controls. Verify that a clear withdrawal yields zero proposals and writes and that a genuinely confirmed cancellation still works. Verify that a received return yields the correct refund status and that Sara can still communicate a pickup when one is actually scheduled.

These six calls came from one tester using a demo shop. A representative rate and independent judge calibration remain open. The two targeted fixes can be compared using trace evidence and manual review.
