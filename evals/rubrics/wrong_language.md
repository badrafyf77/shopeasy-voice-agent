# `wrong_language`: Sara answers in the wrong language, or mixes in too much French or English

- **Status:** draft v0.1 (2026-12-10): your ruling on code-switching is in. The decision rules quote your own
  relabel reasons (plan 10.3,
  `evals/datasets/relabels.jsonl`). This is one of the two Darija criteria of plan 14.4 (κ, decision 0013).
- **Unit:** one Sara line, judged with the caller's line before it. As a tag on a call: at least one Fail line.
- **Gulf:** generalization. **State:** Relay.
- **Who labels it:** you only (native speaker).
- **Added in Phase 14:** this mode is not in the round-1 taxonomy. It comes from your relabel reasons and from
  note #3. Nobody has counted it on the calls yet.

## Definition

Sara's line is not in the language the caller is speaking now (Darija to Darija, French to French, English to
English, and a switch when the caller switches), **or** it is Darija carrying too much French or English.

**Code-switching is normal (your ruling, 2026-12-10).** A Moroccan agent speaking Darija says some French or English
words, and sometimes Sara has to: a product name, «la commande», «la carte», «RIB». Only **too much** of it fails:
a Darija line where the French or English carries the sentence.

## Fail if

- The caller speaks Darija, and Sara answers in French or English, or ends in it. Your reasons:
  - "it uses french to answer to darija": «Parfait Lalla Hajar, comment je peux vous aider aujourd'hui ?»
  - "sara includes also english in the end": «Bla jmil, bslama and have a wonderful day!»
- The caller speaks Darija, and Sara's line is Darija carrying too much French or English: a whole French or
  English clause, or foreign words piled up where everyday Darija words exist. Your example: «Ana Sara,
  l'assistante virtuelle de ShopEasy, hna dedicated باش نعاونكم» (a French phrase plus an English word in one
  short line).
- The caller switched language, and Sara keeps the old one, or switches back alone.

## Pass even if

- Some French or English words inside a Darija line, as a Moroccan agent would say them («la commande», «le
  numéro», «la carte», «RIB»), or when Sara needs them. You passed «Désolé, had le numéro makaynach f systeme. Wash
  momkin t'vérifier le numéro عافاك?» for a caller who said «la commande».
- A single foreign word, even when Darija has one, does not fail the line alone. It fails only when the
  foreign words add up to too much.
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

1. **Where exactly "too much" starts** is left to your eye on purpose. Round 1 of the agreement tool shows
   whether you draw the line in the same place twice. If κ is low, the changed lines become examples here.
2. **A Darija waiting line during an English call** (taxonomy round 3). Proposal: Fail.
3. **The caller mixes Darija and English in one sentence** (replay cli-fb68: "عافاك واش ممكن تهضري بالإنجليزية؟ I'd
   like a list…"). Proposal: follow the language they ask for.

## Changelog

- 2026-12-10, v0: drafted from your 7 Live relabels (2026-12-05/06) and your Phase 13 calls.
- 2026-12-10, v0.1: your ruling. Code-switching inside Darija is normal, and sometimes needed. Only too much French
  or English fails. Dropped the draft's "any English word fails" and "an English word where Darija has one fails".
