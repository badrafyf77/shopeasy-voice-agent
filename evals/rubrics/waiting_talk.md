# Lookup introductions · waiting_talk v3 · 15 December 2026

Sara should briefly describe what she will check in the caller's language, then wait silently for the result.
Use one generated sentence specific to the current question. Skip introductions for direct answers, recaps,
identity checks and confirmations. The UI displays a temporary title and live stage.

The call-level check flags missing, repeated or long introductions (over 14 space-delimited words),
recorded waiting audio, speech during a lookup and possible stray waiting phrases. The length cutoff is
a review heuristic. Inspect the audio for naturalness, language, context, technical wording and promises.
Legacy calls without lookup start events only support the clip and phrase checks.

## Historical v2


A lookup should be silent until Sara has an answer. A single sent waiting clip or spoken progress filler
fails the check. An on-screen loading indicator, a skipped recording or a substantive answer passes.
The unit is one call. The phrase detector flags candidates for review. Sent audio does not prove playback.
The Live fixture also records muted speech attempts as an internal defect.

## Historical v1 rubric

The rules below apply only to the archived labels.

- **Status:** v1 (2026-12-10).
- **Unit:** one call. Fail = at least one lookup with too much waiting talk.
- **Gulf:** generalization (she speaks before `ask_brain` although told not to) and application (the mute).
  **State:** Delegate.
- **Evaluator (Phase 15):** code. Count the Sara lines between the caller's turn and the brain's answer. A judge
  only for "does this line carry content?".

## Definition

For one lookup (one `ask_brain`), the caller hears more than one line that carries no answer. That can be:
- Sara's own line plus the recorded waiting line;
- two recorded waiting lines;
- a filler after the answer has arrived.

## Fail if

- There are two or more lines in a row with no content before one brain answer: «كنقلب…» ("I'm looking…"),
  «خليك معايا» ("stay with me"), «مازال كنتأكد» ("still checking"), or an announcement like "now I'll look at your
  order".
- A waiting line comes when there is no lookup at all (for example before the phone number is known).
- A waiting line comes after the answer was already spoken.

## Pass even if

- There is exactly one waiting line, then the answer.
- There is no waiting line, because the answer came fast.
- One line confirms the identity («دابا تأكدنا من الهوية ديالك», "now your identity is confirmed") and then the
  answer follows with no waiting line.

## Fail examples

- **91d98539, turn 6.** Three lines, all saying "I'm looking for the delivery information": «كنقلب على معلومات
  التوصيل دابا» twice, then «كنقلب على هادشي دابا، خليك معايا». Your note: "it keeps talking too much".
- **7e2f89f9, turn 2.** «كنقلب دابا على معلومات على الطلبية ديالك» ("I'm looking at your order now"), before he
  even gave his number. That is a waiting line with no lookup.
- **cc2fd7a0, turn 5.** «دابا غادي نشوفو المشكل…», «كنقلب في الطلب ديالك…», «راني خدام على المشكل ديالك، ثواني
  ونرجع عندك»: three lines before the brain had even been asked.
- **Replay cli-a18a (Nadia), turn 3.** «واخا مأكدة، دابا كنشوف المعلومات…» ("OK, confirmed, now I'm looking at the
  information"), then the recorded line. This is the one kind still left after round 3.

## Pass examples

- **Replay cli-982a (Reda), turn 3.** One line, «واحد الدقيقة، كنقلب على معلومات الطلبية ديالك» ("one minute, I'm
  looking at your order"), then the answer.
- **Replay cli-34f0 (Reda), turn 4.** No waiting line at all: the answer came in 4.3 s.

## Decisions on borderline cases (v1)

1. **A line that confirms the identity, then one waiting line** (replay cli-56ee, turn 3: «دابا تأكدنا من الهوية
   ديالك… غادي نتحقق من المعلومات ونرجع لعندك»). Is that two lines? **Ruling:** Fail. It is one utterance, but the
   second half is a waiting line of Sara's own, and in a voice call the recorded line plays after it (taxonomy,
   round 3).
2. **One waiting line in the wrong language** (round 3: a Darija filler in an English call). **Ruling:** Pass here,
   and Fail under `wrong_language`.

## Changelog

- 2026-12-10, v0: from your notes on Karim, G1 and G4, and the round-3 replays.
- 2026-12-10, v1: every open question settled with the proposal written under it, to finish Phase 14 (your go: "go ahead and finish phase 14"). Overrule any ruling by editing it here, with a changelog line.
