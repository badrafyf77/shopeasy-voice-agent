# `darija_unnatural`: Sara's Darija does not sound like a Moroccan agent

- **Status:** v1 (2026-12-10). **Gold set:** your 36 labels of round 1 (`evals/agreement/round-1/pass-1.jsonl`;
  decision 0013, your words: "trust my labels … this how customer support should respond"). The rules below are
  Claude's reading of your labels and rewrites; your labels win wherever a rule disagrees with them.
- **Unit:** one Sara line, judged with the caller's line before it. As a tag on a call: at least one Fail line.
- **Gulf:** generalization. **State:** Relay.
- **Who labels it:** you only. Claude's draft agreed with you on 21 of 35 lines (it passed 14 that you failed), so
  an LLM judge of this criterion must be checked against your gold set before it is trusted (Phase 15).
- **Comes from:** note #3: "the darija sounds unnaturel, i need to make examples of how moroccan customer responses
  sounds in real life".

## Definition

A Moroccan customer would notice that this line does not sound like a Moroccan call-centre agent: the words, the
word order or the politeness. Whether it is the *right language* is `wrong_language`. Whether it is written in Latin
letters is `darija_latin`. This criterion is only about how natural it sounds.

**The bar is high (your labels: 32 Fails of 35).** A line passes only if a good Moroccan agent would say it exactly
like that.

## Fail if

- **The line as a whole sounds written, translated or stiff,** so a Moroccan agent would say it differently. The
  words below are the usual signs (the patterns in your rewrites, `evals/darija_examples.md`); one of them alone,
  in a line that otherwise sounds spoken, does not fail it (see "Pass even if"):

  | Sara says | A Moroccan agent says |
  |---|---|
  | «الطلبية», «الطلب» | «الكوموند» |
  | «رقم التلفون», «رقم الهاتف» | «النمرة ديال التيليفون» |
  | «كنعتذر» | «سمح لينا», «سمح ليا» |
  | «تحب…؟», «واش تبغي…؟» | «واش بغيتي…؟» |
  | «أستاذة» | «لالة» |
  | «تأكدنا من الهوية ديالك» | «صافي، تأكدت من المعلومات ديالك» |
  | «في انتظار الموافقة», «قيد الموافقة» | «مازال ما تقبلش», «باقي كنتسناو الموافقة» |
  | «تم … بنجاح», «لذا», «الأمر كيتطلب» | short spoken Darija: «صافي، تلغات…», «خاص…» |
- **Literal or stiff phrasing,** even with Darija words: «كنشوف واش ممكن نرجعو الفلوس دابا» (i03, you wrote «واخا
  خليني نشوف واش نقدر نرجع ليك فلوسك دابا»), «ما عنديش معلومة محددة على وقت التوصيل دابا» (i16).
- **A blunt request** where an agent would soften it: you add «عافاك» and «سمح ليا» (i04, i08, i25). A request
  that is already polite in another way passes without them.
- **Unclear or broken Darija:** «nta meoudah m3ana» (i19), «Makrejtsh» (i34), «l-iɛdadat dyel l-hwiya» (i17).
- **Too bare or abrupt for an agent:** a short phrase where an agent says a full polite sentence (only "do you
  want me to help you", where an agent asks "is there anything else I can help you with?").
- **Wrong gender or address:** «واش نتا هو سلمى؟» (i01).

## Pass even if

- **It sounds like spoken Darija overall,** even if it keeps one word of the table above: you passed a line with
  «تأكدنا من الهوية ديالك» and «الطلب», and your own rewrites keep «الطلب», «خاص الموافقة» or «نرد عليك الخبار».
  A line is not judged by single words, nor for missing «عافاك» when it is otherwise polite.
- **Your own rewrites** are the bar for Pass: a line as natural as them passes.
- French or English words Moroccans use (`wrong_language` decides how much is too much).
- Product names and amounts as they are.

## Pass examples (your labels)

- i13: «كنقلب دابا على معلومات الطلب ديالك، خليك معايا.»
- i35: «التلفزة ديالك Smart TV 43 inch ديال 15 نوفمبر ممكن ترجعها حتى لـ 19 ديسمبر 2026 مع التوصيل بالمجان. واش
  بغيتي نقاد ليك إجراءات الرجوع؟»
- i06: «دابا ملي تأكدنا من الهوية ديالك، غادي نقلب على حالة الطلب ديال التيليفون ديالك.» (Pass, though you also
  wrote a better line: «صافي، دابا تأكدت من المعلومات ديالك…»)

## Fail examples (your labels, with your line)

- i11: «تم إلغاء طلب ZenBook 14 laptop بنجاح، وطلب استرداد المبلغ قيد الموافقة.» → «صافي، تلغات الكوموند ديال
  ZenBook 14 laptop، والفلوس غادي ترجع ليك من بعد الموافقة.»
- i25: «…ممكن تعطيني رقم الهاتف ديالك؟» → «…ممكن تعطيني النمرة ديال التيليفون ديالك عافاك؟»
- i27: «…تعطلات، كنعتذر. تحب نعيطلك من بعد…؟» → «…تعطلات، سمح لينا على التأخير. واش بغيتي نعاود نعيط ليك من بعد…؟»
- i14: «مرحبا بك أستاذة إيمان…» → «مرحبا بيك لالة إيمان…»
- The other 28 are in `evals/darija_examples.md`.

## Changelog

- 2026-12-10, v0: the skeleton, plus your one relabel reason.
- 2026-12-10, v1: rules and examples from your 36 round-1 labels and 34 rewrites (pass 2 dropped, decision 0013).
- 2026-12-10, v1.1 (Phase 15, judge tuning on dev): the table is a list of signs, not automatic Fails; one sign in a
  line that sounds spoken passes, as your Pass label and your own rewrites show. Softeners: only blunt requests fail.
  A bare, abrupt phrase fails.
