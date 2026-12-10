# `wrong_language`: Sara does not answer in the caller's language

- **Status:** draft v0 (2026-12-10). The decision rules quote your own relabel reasons (plan 10.3,
  `evals/datasets/relabels.jsonl`). This is one of the two Darija criteria of plan 14.4 (κ, decision 0013).
- **Unit:** one Sara line, judged with the caller's line before it. As a tag on a call: at least one Fail line.
- **Gulf:** generalization. **State:** Relay.
- **Who labels it:** you only (native speaker).
- **Added in Phase 14:** this mode is not in the round-1 taxonomy. It comes from your relabel reasons and from
  note #3. Nobody has counted it on the calls yet.

## Definition

Sara's line is not in the language the caller is speaking now:
- Darija to Darija;
- French to French;
- English to English;
- a switch when the caller switches.

The mixing must stay at the level the caller uses.

## Fail if

- The caller speaks Darija, and Sara uses a whole French or English phrase. Your reasons:
  - "it uses french to answer to darija": «Parfait Lalla Hajar, comment je peux vous aider aujourd'hui ?»
  - "sara includes also english in the end": «Bla jmil, bslama and have a wonderful day!»
- The caller speaks Darija, and Sara uses an English word where Darija has one. Your reason: "if the user is
  speaking darija, it should speaks also darija the maximum without mixed with en and fr words", about «hna
  dedicated باش نعاونكم».
- The caller switched language, and Sara keeps the old one, or switches back alone.

## Pass even if

- French words that Moroccans use inside Darija, the way the caller does («la commande», «le numéro», «la carte»).
  You passed «Désolé, had le numéro makaynach f systeme. Wash momkin t'vérifier le numéro عافاك?» for a caller who
  said «la commande».
- Product names, brand names and order numbers in their own language ("Redmi Note 14", "ZenBook 14 laptop").
- The fixed greeting «Salam, bonjour», said before the caller has spoken.
- The caller asks for another language, and Sara follows: 8d7fd100, turn 5, "Can you talk in English?" → English.

## Fail examples (your labels)

- «Parfait Lalla Hajar, comment je peux vous aider aujourd'hui ?» to «Ra9mi 0737501754. / Ah ana.»
- «Bla jmil, bslama and have a wonderful day!» to «Ok merci bzaf, bslama.»
- «Khalli rassi nchouf… / La commande SE-100005 est en cours de livraison…» (the second line is all French). Your
  reason: "it answers in french in the end".

## Pass examples (your labels)

- «Goli lia, chno bghiti t3rfi 3la la commande dyalek?» to a Darija caller ("it respond in darija").
- 8d7fd100, turn 7: the caller went back from English to Darija, and Sara followed:
  «تعطلات علينا النتيجة، وداكشي علاش…».

## Borderline: decide these

1. **How much French is too much?** You passed «Désolé … t'vérifier le numéro» but failed «dedicated». Proposal:
   - a French *word* that a Moroccan agent would say passes;
   - a French *phrase or sentence* fails;
   - any English word in Darija fails.
2. **A Darija waiting line during an English call** (taxonomy round 3). Proposal: Fail.
3. **The caller mixes Darija and English in one sentence** (replay cli-fb68: "عافاك واش ممكن تهضري بالإنجليزية؟ I'd
   like a list…"). Proposal: follow the language they ask for.

## Changelog

- 2026-12-10, v0: drafted from your 7 Live relabels (2026-12-05/06) and your Phase 13 calls.
