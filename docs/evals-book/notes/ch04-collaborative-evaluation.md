# Ch 4 — Collaborative Evaluation Practices (notes)

Source: `docs/evals-book/chapters/ch04.md`. Fig 4-1 = the 9-step workflow.

Why: labels are subjective and individually inconsistent (same person, different day). Noisy labels poison everything above them (counts, judges, decisions). **Criteria drift** is normal (Notion: dedicated team writes "what good looks like" rubrics per feature; Shankar et al. 2024d: developers revise past labels as they see more). Rubrics must evolve.

## Benevolent dictator (single expert) — likely our model
- One principal domain expert whose judgment = ground truth. Works when: trusted authority, criteria within their expertise, labeling volume fits one person. They also discover preferences they couldn't state upfront by reviewing traces.
- Examples: **a customer service director for a support chatbot**; founder/CEO in a startup.
- **Independent developer = you are the domain expert by default**: be honest about your expertise and **regularly validate assumptions against real user feedback**; if leadership is the expert, make sure they reflect user needs, not personal taste.
- Limits → need multiple annotators when: domain too complex for one person, criteria contested, or you must show the process is rigorous/unbiased.
- (For ShopEasy: the user is the benevolent dictator; a native Darija/French speaker reviewer for language-specific criteria is a second annotator → measure κ on those criteria only.)

## 9-step collaborative workflow
Label many criteria in one pass, but **measure agreement and align per criterion** (factual errors agree easily; tone/persona don't).
1. Assemble ≥2 annotators (domain/stakeholder perspective).
2. **Draft rubrics**, one per criterion: working definition + a few Pass/Fail examples (from error analysis).
3. **Shared set of 20–50 traces**, deliberately include **borderline/ambiguous** cases.
4. **Label independently** — no discussion (else correlated judgments hide ambiguity).
5. Measure **IAA per criterion** (Cohen's κ).
6. Alignment session per criterion on disagreements.
7. Revise rubrics.
8. Iterate on new examples until **κ ≥ 0.6** per criterion.
9. Finalize rubric + **consensus gold dataset** (proves humans can apply it; ground truth for judges in ch5).

## Agreement metrics
- Percent agreement P_o misleading with skew: 90% Pass → chance agreement 0.82. Gets worse as the system improves.
- **Cohen's κ = (P_o − P_e)/(1 − P_e)**, P_e = Σ_label P(label, A)·P(label, B). Worked: 85% raw → κ ≈ 0.48.
- Landis & Koch: <0 poor · 0–.20 slight · .21–.40 fair · .41–.60 moderate · .61–.80 substantial · .81–1 almost perfect.
- Targets by use: rubric iteration ≈ 0.5 ok; **validating an LLM judge ≥ 0.6**; training/regulatory ≥ 0.7. Subjective tasks: 0.4 is already progress.
- **Human IAA is a ceiling for the judge** (judge can't reliably beat noisy labels).
- κ well below 0.6 → **stop labeling more**, look at disagreements (e.g., split "persona match" into "includes relevant info" + "avoids mismatched framing": κ 0.3–0.4 → better).
- Python `cohens_kappa` in chapter (edge case P_e == 1).
- Others: **Fleiss's κ** (≥3 raters), **weighted κ** (ordinal; quadratic weights), **Krippendorff's α** (missing data, any #raters, any scale; α ≥ 0.8 reliable, 0.67–0.8 tentative).
- Prefer **binary Pass/Fail** over ordinal 1–5 until you have a specific need.
- ⚠ Sidebar: **don't use κ to validate an LLM judge against gold labels** — that's classification vs truth: use **precision/recall, TPR/TNR**, to know if the judge is too lenient (misses bad) or too strict (flags good). κ is for peers.

## Alignment sessions
Prep: share κ per criterion, list disputed traces with each label + notes, **neutral moderator**.
Per disagreement: What did each annotator think? Where does the rubric fail (which word/gap)? **What change would make future annotators agree?** Timebox ~5 min/case, flag and move on.
Rubric fixes: **clarify wording** (explicit boundaries per persona), **add Pass/Fail examples** from the edge case, **decision rules** ("Pass only if X explicitly connects to Y"), **split the criterion**, **acknowledge irreducible ambiguity + tiebreaker rule**.
Avoid: majority voting to fix rubrics (only last resort for final labels once rubric stable); adversarial discussions; **undocumented changes** (write every change + reason).
Escalation: senior expert makes binding ruling → into rubric.
**Save everything**: gold set + docs for judge validation, fine-tuning, auditing, future iteration.

## Pitfalls
- Skipping independent annotation (groupthink).
- Vague initial rubric (frustrating round 1).
- Only percent agreement.
- **Temporal drift of annotators** (fatigue, new context, more examples → more lenient/strict): **relabel a 10–15 trace anchor set** periodically.
- **Synthetic-annotator collusion**: annotators using the same LLM → high κ from shared LLM bias.
- Relitigating past labels instead of future consistency.

## Outputs
Refined rubric (new annotator can apply it uncoached) · gold consensus dataset · documented edge-case decisions.
