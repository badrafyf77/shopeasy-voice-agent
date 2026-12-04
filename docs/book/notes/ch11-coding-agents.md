# Ch 11 — Optimizing Coding Agents with DSPy (notes)

Source: `docs/book/chapters/ch11.md`. Most common DSPy production use today: **optimize skill/instruction text** (SKILL.md, AGENTS.md/CLAUDE.md, SOUL.md, tool descriptions). A skill is software written in English; untested skills = hidden prompt debt.

## Failed sessions → dataset ("back-pocket evals", Yegge)
Per failure note 4 things: **input**, **what you wanted**, **what went wrong** (own words, `failure_mode` tag), **corrected output** (gold). 5–10 is the floor (~a week of usage). Author doesn't even write a skill before 5–10 occurrences; writes it first, optimizes only if it fails.

## `optimize_anything` (GEPA repo, no DSPy dependency)
```python
from gepa.optimize_anything import optimize_anything, GEPAConfig, EngineConfig, ReflectionConfig
def evaluator(candidate: str, example: dict) -> tuple[float, dict]:   # 2nd kwarg MUST be named `example`
    out = run(candidate, example); score, breakdown = grade(out, example)
    return score, {"input": ..., "generated": out[:2000], "expected": ..., "failure_mode": ..., "breakdown": breakdown}
result = optimize_anything(seed_candidate=text, evaluator=evaluator, dataset=seeds, objective="...",
    config=GEPAConfig(engine=EngineConfig(max_metric_calls=100, run_dir=..., track_best_outputs=True, cache_evaluation=True),
                      reflection=ReflectionConfig(reflection_lm="...")))
result.best_candidate
```
- **side_info = Actionable Side Information (ASI)** = the "gradient" for text: errors, traces, expected vs actual diff, per-dimension breakdown, even images. Score alone gives nothing to fix.
- Tips: kwarg named `example`; cap budget (100 first pass); informative side_info; **keep rollback copy in git**; **human final review** (catches broken unspoken conventions).
- gskill: empty seed skill → Mini-SWE-Agent 24%→93% (Bleve), 55%→82% (Jinja); **skill learned on cheap agent transfers to stronger** (Haiku 4.5: 79.3%→98.3%, faster sessions).

## CLIs with DSPy ("incremental determinism")
- Sessions → skills → evals → scripts. Keep model where judgment helps, code where it doesn't.
- Task decomposition into narrow Signatures (`ExtractImageBriefs`, `WriteImagePrompt`, `ScoreImageAgainstBrand` with `score` + actionable `feedback`) each with its own `pred_name` for GEPA per-predictor credit assignment; external API calls stay plain code.
- `SlotGenerator` (write prompt → generate → judge) wrapped by `dspy.Refine(N=3, reward_fn=lambda a,p: p.score, threshold=0.8)` inside `ImagePopulator`.
- **Two loops at two timescales**: Refine fixes *this run*; GEPA rewrites persistent instructions for *future runs*.
- Separate predictor calls avoid one ever-growing agent context.
- **Synthetic task generation**: `SyntheticImageTaskGenerator(seed_failures, num_to_generate -> new_tasks)`; 10 real + 50 synthetic; ensures every failure mode appears in train (fixed earlier problem where single-occurrence failures landed only in test). Synthetic fingerprints acceptable for bootstrapping.
- **Testing cheaper models**: `with dspy.context(lm=cheap): dspy.GEPA(..., reflection_lm=strong).compile(student=...)`. Reflection LM must be strong ("weak models propose weak prompts"). If one predictor can't close the gap, keep only that one on the strong LM.

## Self-evolving agents
- **Skill discovery with RLM**: `DiscoverSkill(session_texts: list[str] -> skill_md)` — summarize each transcript, cluster, write SKILL.md for dominant intent, **skip groups < 2**. Host reads files (Deno sandbox can't). Output is a draft: edit, then optimize. 3-session cluster = signal; 2 = noise. Weekly cron → PR for review.
- **AGENTS.md regression testing**: 20 antipattern cases `{task, antipattern, tell}`; judge returns PASS/FAIL with the specific tell (pure pattern recognition). Weak seed → 80-call run learns rules that move the metric. Notes: optimizer **drops rules without a test case** (read the regression list, add cases for rules you care about); judge sees plan not execution; **rerun the sweep on every edit**. Anthropic removed >80% of Claude Code's system prompt for Claude 5 without loss — every rule must earn its place.
- **Clawsona (SOUL.md persona)**: no gold responses needed — a **rubric** (Molty 8 rules) + judge per-rule PASS/FAIL + `SCORE: 0-1`. Three model slots: TASK_LM (production model, temp 0.7), **JUDGE_LM deterministic temp 0.0**, REFLECTION strong. 50 calls, 19 min: 0.345 → 0.95 → 0.962.
  - **Adversarial prompts on purpose** (apology to $400K customer, farewell) prevent saturation/trivial satisfaction; a 1.0 means your eval is too easy. On saturation, add prompts the winner can't handle, don't tighten the rubric.
  - Multi-objective: split `scores` per rule → Pareto frontier keeps register-specific candidates.
  - Raise `reflection_minibatch_size` to 5 if real improvements lose to minibatch noise.

## Optimizer is a commodity
TextGrad, SkillOpt, APE, OPRO, Promptbreeder, Karpathy's autoresearch. `Flex` lets GEPA rewrite program structure. DSPy's lasting value: forces you to define inputs/outputs, modules, dataset, metric.

## Closing
"You work very hard on the eval, and the program works very hard to pass it." Writing the eval is the job that stays ours.

## For ShopEasy
- Our project has CLAUDE.md/skills for Claude Code → apply AGENTS.md regression sweep idea to our own repo instructions (optional).
- **Supervisor persona/voice prompt = SOUL.md analog** → rubric judge (voice rules: short, no lists, warm, no filler openers, confirm before risky action) + adversarial prompts (angry customer, injection, off-topic, legal threat) + `optimize_anything` or GEPA.
- **Tool descriptions are optimizable text** → measure tool-selection accuracy, optimize docstrings.
- Keep a `docs/failures/` log per bad call (input, wanted, wrong, gold) → seed set; expand synthetically to 10 real + 50 synthetic per layer.
- Cheap-model push: optimize on a small fast model for latency, strong reflection LM; keep only the refund reasoner on a strong model if needed.
