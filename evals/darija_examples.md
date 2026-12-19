# How Moroccan customers and agents really talk

Wording from a native speaker, used by the [`darija_unnatural`](rubrics/darija_unnatural.md) and
[`wrong_language`](rubrics/wrong_language.md) rubrics. Sara writes Darija in Arabic letters and keeps French words the
way Moroccans say them. Use these as training examples only, never in a test or golden set.

The 36 labelled lines, 34 of them with a native rewrite, are in `agreement/round-1/`: `items.yaml` holds what the caller
and Sara said, `pass-1.jsonl` the label and the rewrite.

## Customers, from real calls

- «سلام، المهم أنا رضا، كومونديت واحد التيليفون ولكن مازال ما وصلنيش.» (0d5d4d25)
- «سلام، أنا كريم، و كومونديت واحد الكوموند بغيت نرجعها حيت ماعجبتنيش.» (91d98539)
- «سلام، بغيت التلفزة اللي خديت من عندكم خاسرة.» (cc2fd7a0)
- «ماشي بغيت نرجع التليفون ديالي، دابا هو خاصو يكون وصل. ومازال ما وصلش، ما فهمتش علاش.» (7e2f89f9)
- «ولكن هذه المعلومة مهمة، علاش ملي سولتُك فالأول قلتي لي ما عندكش معلومات…» (692b49a0)

## Patterns in the rewrites

| Sara says | Native rewrite |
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

## Greetings and apologies

- Open with «سَلَام عليكم». Say *sa-lam*, with both vowels audible and no article before it.
- Keep the Darija greeting free of «بونجور».
- In «وعليكم السلام، كلشي بخير، الحمد لله. كيفاش نقدر نعاونك اليوم؟», use «كيفاش نقدر» for the offer to help.
- Use «سمح ليا» for an apology in Darija.

## Feedback from blind listening

- **Acknowledgements:** The reviewer flagged «خاطري» at the start of a reply. When an acknowledgement
  fits, «واخا», «أوكي» or «صافي» sounds more natural to them. Sara can also go straight to the answer.
- **Phone number:** The reviewer prefers «تأكد من الرقم» to «تثبت من الرقم» and approved the second round's
  spoken phone-number recheck.
- **Preference by task:** The reviewer preferred the revised refund-options reply. They preferred the current
  handoff reply overall and flagged its opening acknowledgement. The first round also favored the current
  refund-status reply.
- **Callback confirmation**, approved as spoken:

> واخا، شي حد من سرفيس كليان غادي يعيط عليك في ظرف 24 ساعة.
