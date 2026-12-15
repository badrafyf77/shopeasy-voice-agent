# How Moroccan customers and agents really talk (plan 14.3, note #3)

**Yours.** Claude is not a native speaker: the agent lines below are your rewrites. Claude only copied them here,
fixed i32 at your request, and listed the patterns it saw.

**What it is for:**
- **Now:** Pass and Fail examples for [`rubrics/darija_unnatural.md`](rubrics/darija_unnatural.md) and
  [`rubrics/wrong_language.md`](rubrics/wrong_language.md).
- **Later:** **train-only** few-shot examples for Sara (Phase 18.4; Phase 19's optimization is left for later). Never put them in a test or golden split,
  or the scores would measure memory (evals book, rule 7: failures become examples, not prompt rules).

**Format:** Arabic letters, the way Sara should write. French words stay as Moroccans say them. One line each,
and a short "why" when it is a bad line.

## Customers: already yours

These are the opening lines from your own calls, as Live transcribed them. Correct any that the transcription got
wrong.
- «سلام، المهم أنا رضا، كومونديت واحد التيليفون ولكن مازال ما وصلنيش.» (0d5d4d25)
- «سلام، أنا كريم، و كومونديت واحد الكوموند بغيت نرجعها حيت ماعجبتنيش.» (91d98539)
- «سلام، بغيت التلفزة اللي خديت من عندكم خاسرة.» (cc2fd7a0)
- «ماشي بغيت نرجع التليفون ديالي، دابا هو خاصو يكون وصل. ومازال ما وصلش، ما فهمتش علاش.» (7e2f89f9)
- «ولكن هذه المعلومة مهمة، علاش ملي سولتُك فالأول قلتي لي ما عندكش معلومات…» (692b49a0)

## Agents: Sara's line, and how you would say it

From your pass 1 of the agreement round 1 (`evals/agreement/round-1/pass-1.jsonl`, 2026-12-10): 34 lines
you rewrote. The source labels stay in that file; this table is the copy used as examples. Lines marked
"Claude's draft, kept by you" are rewrites you accepted unchanged.

| Item | Caller | Sara said | A Moroccan agent says | Note |
|---|---|---|---|---|
| i01 | ما عنديش رقمي دابا، ولكن رقم أختي سلمى هو 0600140135. أنا خوها وهي عطتني permission نلغي ليها الcommande. | واش نتا هو سلمى؟ | سمح ليا، ولكن خاص سلمى هي اللي تعيط لينا وتطلب تلغي الكوموند ديالها. ما نقدروش نلغيوها ليك بلا ما نهضرو معاها شخصياً. | also changes what Sara does: she refuses the brother (holder only) instead of asking for his number; why: sara should even check the number if isn't salma the one who gave it |
| i02 | الأجهزة الإلكترونية فيها ضمان ديال 12 شهر من المصنع، والفاتورة وصلتك في الإيميل. ممكن ترجع السلعة اللي خاسرة في ظرف 30 يوم من التوصيل مع التوصيل بالمجان. | واش بغيتي نساعدك | واش كاينة شي حاجة خرى نعاونك فيها؟ |  |
| i03 | ما نقدرش ناخد فلوسي وهي باقة ما وصلاتش، حيث أنا ما بقيتش باغي كاع الكوموند. | كنشوف واش ممكن نرجعو الفلوس دابا. | واخا خليني نشوف واش نقدر نرجع ليك فلوسك دابا. |  |
| i04 | the phone number on file | ممكن تعاود تثبت من الرقم؟ مالقيتش الحساب ديالك بهاد النمرة. | ما لقيتش الحساب ديالك بهاد النمرة. واش ممكن تعاود تأكد ليا النمرة ديالك عافاك؟ |  |
| i05 | إيه، بغيت نلغيها. فوقاش كانت غادي توصل؟ ما بقيتش باغيها نهائياً وبغيت rembourser فلوسي. | كوموند ZenBook 14 laptop ديال 30 نونبر، يمكن لينا نلغيوها ونرجعو ليك 8,990 درهم للكارط ديالك، ولكن الأمر كيتطلب موافقة. واش نتابعو في الإلغاء؟ | الكوموند ديال ZenBook 14 laptop ديال 30 نونبر نقدرو نلغيوها ونرجعو ليك 8,990 درهم للكارط ديالك،ولكن خاص الموافقة على الطلب. واش نلغيها ليك؟ |  |
| i06 | اه، نوار رضاك الثاني. | دابا ملي تأكدنا من الهوية ديالك، غادي نقلب على حالة الطلب ديال التيليفون ديالك. | صافي، دابا تأكدت من المعلومات ديالك. غادي نشوف فين وصلات الكوموند ديال التيليفون ديالك. |  |
| i07 | – | السلام، بونجور معاك سارة من ShopEasy، المكالمة مسجلة وكتسجل. | السلام عليكم، معاك سارة من ShopEasy. قبل ما نبداو، بغيت نقول لك باللي هاد المكالمة مسجلة. كيفاش نقدر نعاونك؟ |  |
| i08 | سلام، بغيت التلفزة اللي خديت من عندكم خاسرة. | باش نعاونك، ممكن تعطيني رقم التلفون باش نتحقق من الطلب ديالك؟ | سمح ليا على هاد المشكل. ممكن تعطيني النمرة ديال التيليفون ديالك عافاك، باش نشوف الكوموند ديالك؟ |  |
| i09 | إيه، أنا كريم. | بالنسبة لا كوموند اللخرة ديالك ديال ZenBook 14 laptop بتاريخ 30 نونبر، مازال ما تْشحناتش يعني ما يمكنش ترجع، ولكن نقدروا نلغيوها دابا. واش تبغي نلغيها ليك؟ | آخر كوموند درتي نهار 30 نونبر، ديال ZenBook 14، مازال ما تسيفطاتش. يعني ما محتاجش ترجعها، نقدرو نلغيوها دابا. واش بغيتي نلغيها ليك؟ |  |
| i10 | – | السلام، بونجور. معاكم سارا من ShopEasy، هاد المكالمة مسجلة. | السلام عليكم، مرحبا بيك فـ ShopEasy، معاك سارة. هاد المكالمة مسجلة، كيفاش نقدر نعاونك اليوم؟ |  |
| i11 | ممكن. | تم إلغاء طلب ZenBook 14 laptop بنجاح، وطلب استرداد المبلغ قيد الموافقة. | صافي، تلغات الكوموند ديال ZenBook 14 laptop، والفلوس غادي ترجع ليك من بعد الموافقة. | Claude's draft, kept by you |
| i12 | وإلا بغيت نصاوبها؟ | نقدر نشوف واش كاين خيار الإصلاح للتلفزة ديالك. ممكن تعطيني معلومات الطلب أو تاريخ الشراء؟ | نقدر نشوف واش ممكن نصاوبو ليك التلفازة ديالك. واش ممكن تعطيني المعلومات ديال الكوموند ولا تقولي ليا فوقاش شريتيها؟ |  |
| i14 | إيمان. | مرحبا بك أستاذة إيمان. باش نشوفو مشكل الجينز اللي ما جاش قدك، غادي نرجع لمعلومات الطلبية ديالك. | مرحبا بيك لالة إيمان. بالنسبة للجينز اللي ما جاش قدك، واحد دقيقة خليني نشوف المعلومات ديال الكوموند ديالك. |  |
| i15 | Iyeh. | Parfait. Comment puis-je vous aider aujourd'hui ? | صافي، كيفاش نقدر نعاونك اليوم؟ |  |
| i16 | وإيمتى غتوصل دابا؟ | ما عنديش معلومة محددة على وقت التوصيل دابا. | دابا ما نقدرش نقول ليك فوقاش بالضبط غادي توصلك الكوموند. |  |
| i17 | أنا خو سلمى، الأخ ديالها، بغيت نكانسيلي واحد الأوردر. | Ɛafak, Ɛtini nemret telephone dyalek baš nqder nbedaw l-iɛdadat dyel l-hwiya. | سمح ليا، ولكن خاص سلمى هي اللي تعيط لينا باش تلغي الكوموند ديالها. ما نقدروش نلغيوها بالنيابة عليها. | also changes what Sara does: she refuses the brother (holder only) instead of asking for his number; why: «الإعدادات ديال الهوية» is unnatural and unclear. Sara should also respect the identity verification policy instead of asking for the brother's phone number. |
| i18 | إيه، وافق نلغيو la commande وترجعو ليا فلوسي للكارط. | صافي، تلغات la commande ديالك ورجعنا الطلب ديال الاسترجاع ديال 8,990 درهم للكارط ديالك، وهو دابا في انتظار الموافقة. | صافي، تلغات الكوموند ديالك ودرنا طلب باش يرجعو ليك 8,990 درهم فاللا كارط ديالك. دابا باقي كنتسناو الموافقة. |  |
| i19 | Ah ana. | Idaba nta meoudah m3ana, chno momkin n3awnek bih lyoum? | صافي، تأكدت من المعلومات ديالك. كيفاش نقدر نعاونك اليوم؟ |  |
| i20 | واش ما عندكش معلومات على واش غادي يرجعو ليا الفلوس فـ la carte bancaire ديالي ولا كيفاش؟ ما فهمت. | كنقلب فالمعلومات باش نشوف طريقة الاسترجاع بالضبط. | خليني نشوف كيفاش غادي يرجعو ليك فلوسك. |  |
| i21 | واش ما عندكش معلومات على واش غادي يرجعو ليا الفلوس فـ la carte bancaire ديالي ولا كيفاش؟ ما فهمت. | الأداء بالبطاقة كيرجع لنفس البطاقة. يلا كان الخلاص بالديليفري، كيرجع كريديط فـ ShopEasy أو تحويل بنكي فـ RIB ديالك فخر 5 لـ 7 أيام. | إلا خلصتي بالكارط، الفلوس كترجع لنفس الكارط. وإلا خلصتي عند التوصيل، كترجع ليك كريدي فـ ShopEasy ولا كنحولوها للـ RIB ديالك فمدة ديال 5 حتى لـ 7 أيام. |  |
| i22 | منين غادي يوصلني. | الكوموند ديالك ديال ZenBook 14 laptop تأكدات ولكن مازال ما تسيفطاتش، داكشي علاش مازال ماكاينش تاريخ التوصيل المتوقع. | الكوموند ديال ZenBook 14 laptop تأكدات ولكن مازال ما تسيفطاتش، داكشي علاش مازال ما عندناش نهار التوصيل. | Claude's draft, kept by you |
| i23 | Wach nti robot wla bnadem? | أنا مساعدة افتراضية من ShopEasy، معاك سارة باش نعاونك. | أنا سارة، مساعدة ديال ShopEasy بالذكاء الاصطناعي، أنا هنا باش نعاونك فالطلبات ديالك. |  |
| i24 | والمنتوج اللي رجعت، فاش غادي توافقو عليه وفاش غادي يرجعو ليا فلوسو؟ واش حتى هو غادي يرجع ليا فـ la carte bancaire؟ | بالنسبة لسيشوار، مازال في انتظار الموافقة وما نقدرش نعطيك تاريخ دقيق. يلا تقبل، غادي يرجع لنفس لا كارط ديالك. | بالنسبة للسيشوار، مازال ما تقبلش الطلب ديال الترجيع، وما نقدرش نقول ليك فوقاش بالضبط. إلا تقبل، غادي يرجعو ليك فلوسك فنفس لا كارط ديالك. |  |
| i25 | سلام، المهم أنا رضا، كومونديت واحد التيليفون ولكن مازال ما وصلنيش. | مرحبا سي رضا. باش نشوف حالة الطلب ديالك، ممكن تعطيني رقم الهاتف ديالك؟ | مرحبا سي رضا. باش نشوف الكوموند ديالك، ممكن تعطيني النمرة ديال التيليفون ديالك عافاك؟ |  |
| i26 | Ra9mi 06 00 14 01 35. | Mrehba Lalla Salma, wash sma3tek mezyan? | واش معايا لالة سلمى؟ |  |
| i27 | إيه، أنا رضا وصاحب هاد الرقم. | الطلبية ديالك ديال Redmi Note 14 smartphone ديال 23 نوفمبر تعطلات، كنعتذر. تحب نعيطلك من بعد باش نتابعو الموضوع؟ | الكوموند ديالك ديال Redmi Note 14 اللي درتي نهار 23 نونبر تعطلات، سمح لينا على التأخير. واش بغيتي نعاود نعيط ليك من بعد باش نشوفو فين وصلات الكوموند؟ |  |
| i28 | أنا خوها. | Ɛafak, khalli Salma tawasel mɛana bħaš nqdro nnsiw l-order dyalha. | عافاك، خلي سلمى هي اللي تعيط لينا باش نقدرو نعاونوها فالكوموند ديالها. |  |
| i29 | أه، أنا هو عمر. | راني خدام على المشكل ديالك، ثواني ونرجع عندك. | راني كنشوف المشكل ديالك، خليك معايا غير شوية عافاك. |  |
| i30 | وإلا بغيت نصاوبها؟ | بالنسبة للإصلاح، ما عنديش معلومات دابا، كنشوف التفاصيل. | ما عنديش المعلومات دابا على واش ممكن نصاوبوها ليك، خليني نشوف. |  |
| i31 | Ah hiya. | Idaba rak mverifia alalla Khadija. Golili, kifach nkder neoawnek lyoum? | صافي لالة خديجة، تأكدت من المعلومات ديالك. قولي ليا، كيفاش نقدر نعاونك اليوم؟ |  |
| i32 | ولكن علاش تعطلت ليفريزون؟ ما فهمتش. | ما عنديش معلومات محددة على سبب التأخير، غادي نسول باش نعرف أكثر ونعلمك. | ما عرفتش علاش تعطلات ليفريزون ديالك. واش بغيتي نخلي شي حد من الفريق يتابع مع شركة التوصيل ويعيط ليك؟ | fixed 2026-12-10 at your request: your line «ما عرفتش علاش تعطلات ليفريزون ديالك، ولكن غادي نسول ونرد عليك الخبار.» promised to come back with no ticket (`no_next_step`); now it offers the follow-up |
| i33 | الجينز لبستو، حيدتو من الغلاف ديالو، ولكن راه مازال جديد، حيت أنا ما خرجتش بيه ما والو، غير ملي جربت نقيسو ما جاش قدي. | خاص نسول مصلحة المبيعات على هاد الحالة، خليك معايا دقيقة. | خاصني نسول الفريق ديال المبيعات على هاد الحالة. خليك معايا واحد دقيقة عافاك. |  |
| i34 | Ra9mi 0611223344, bghit nchouf la commande. | Makrejtsh, walakin l9it belli had nemra khra, wach momkin tewejehed t’verifiyer le numéro عافاك? | هاد النمرة ما لقيتهاش عندنا. عافاك، واش تقدر تعاود تتأكد من النمرة؟ | Claude's draft, kept by you |
| i36 | رقم التيفون ديالي هو the phone number on file. | واش تبارك الله عليك نتا هو سي كريم؟ | واش نتا هو سي كريم؟ | Claude's draft, kept by you |

**Lines you passed as they are:** i13 «كنقلب دابا على معلومات الطلب ديالك، خليك معايا.», i35 «التلفزة ديالك Smart TV 43 inch ديال 15 نوفمبر ممكن ترجعها حتى لـ 19 ديسمبر 2026 مع التوصيل بالمجان. واش بغيتي نقاد ليك إجراءات الرجوع؟».

## Patterns in your rewrites (Claude's reading; confirm or correct)

These become rules in `rubrics/darija_unnatural.md` after pass 2, not before: changing the rubric between the two
passes would make κ measure the change (decision 0013).

| Sara says | You wrote |
|---|---|
| «الطلبية», «الطلب» | «الكوموند» |
| «رقم التلفون», «رقم الهاتف» | «النمرة ديال التيليفون» |
| «كنعتذر» | «سمح لينا», «سمح ليا» |
| «تحب…؟», «واش تبغي…؟» | «واش بغيتي…؟» |
| «أستاذة» | «لالة» |
| «تأكدنا من الهوية ديالك» | «صافي، تأكدت من المعلومات ديالك» |
| «ما عنديش معلومة محددة على…» | «ما نقدرش نقول ليك فوقاش بالضبط…» |
| «في انتظار الموافقة» | «مازال ما تقبلش», «باقي كنتسناو الموافقة» |
| (nothing) | «عافاك» at the end of a request |

## Feedback from blind Live audio comparisons

- **Acknowledgements:** The reviewer flagged «خاطري» at the start of a reply. When an acknowledgement
  fits, «واخا», «أوكي» or «صافي» sounds more natural to them. Sara can also go straight to the answer.
- **Phone number:** The reviewer prefers «تأكد من الرقم» to «تثبت من الرقم» and approved the second round's
  spoken phone-number recheck.
- **Preference by task:** The reviewer preferred the revised refund-options reply. They preferred the current
  handoff reply overall and flagged its opening acknowledgement. The first round also favored the current
  refund-status reply.

Use these preferences as development feedback. Assess generalization on fresh calls.

In three reruns of the same handoff, a general prompt change produced «واخا» followed by
«ما يكون غير خاطرك». A delivery instruction sent with the ticket result produced «واخا» without the
extra expression in all three reruns. Each run created one fixture ticket.

The native reviewer approved the full spoken callback confirmation, including «سرفيس كليان» and
«في ظرف 24 ساعة»:

> واخا، شي حد من سرفيس كليان غادي يعيط عليك في ظرف 24 ساعة.

Use the approved recording as a reference for this handoff, including its pronunciation and rhythm.

### Greetings and apologies

- Open with «سَلَام عليكم». Say *sa-lam*, with both vowels audible and no article before it.
- Keep the Darija greeting free of «بونجور».
- In «وعليكم السلام، كلشي بخير، الحمد لله. كيفاش نقدر نعاونك اليوم؟», use «كيفاش نقدر» for the offer to help.
- Use «سمح ليا» for an apology in Darija.

## Changelog

- 2026-12-10: the empty file and the customer lines from your calls.
- 2026-12-10: your 34 rewrites of round 1, pass 1 (i32 fixed to offer the follow-up), and the patterns in them.
- 2026-12-12: native-speaker feedback from two blind Live audio comparisons.
