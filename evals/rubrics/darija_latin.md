# `darija_latin`: Darija written in Latin letters

- **Status:** v1 (2026-12-10).
- **Unit:** one call (any Sara line).
- **Gulf:** specification (fixed by F: Darija in Arabic letters). **State:** Relay.
- **Evaluator (Phase 15):** code. Darija words in Latin script, digits used as letters (3, 7, 9), or ɛ, š, ħ.

## Definition

Sara writes Darija in Latin letters (arabizi), with digits for Arabic sounds or with odd characters. It matters
because Sara's text is what the voice reads, and what the caller sees.

## Fail if

- A Darija word is in Latin letters: «Marhba Sid Karim. Bach n3wnk, 3afak 3tini numiro».
- A line uses ɛ, š, ħ or digits as letters: «Meɛak Sara men ShopEasy».

## Pass even if

- A product name, a brand, an order number, "ShopEasy".
- A French word the caller also used, written in French («la commande», «la carte bancaire»).
- The fixed greeting «Salam, bonjour».

## Fail examples

- **2eabff40, turn 0.** «Meɛak Sara men ShopEasy, l-moukalama masjjala…». Your note: "weird darija, in latine
  characters, and keep using random chars like ɛ š".
- **91d98539, turn 1.** «Bach n3wnk, 3afak 3tini numiro d-tilifoun».
- **692b49a0, turn 0.** «Ana Sara men ShopEasy, had l-mokalama msjjala w mktoba».

## Pass example

- **7e2f89f9, turn 4.** «طلبيتك ديال Redmi Note 14 ديال 1 دجنبر معطلة… معا Atlas Courier فـ Rabat hub»: Arabic
  letters, with names in Latin.

## Decisions on borderline cases (v1)

1. **The caller writes in arabizi** (692b49a0, turn 1: «Salam. Mohim, knt rjjt…»). Should Sara mirror it? **Ruling:**
   no. The text is read aloud, so Arabic letters are always right.

## Changelog

- 2026-12-10, v0: from your G13 and G7 notes.
- 2026-12-10, v1: every open question settled with the proposal written under it, to finish Phase 14 (your go: "go ahead and finish phase 14"). Overrule any ruling by editing it here, with a changelog line.
