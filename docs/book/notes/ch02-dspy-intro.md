# Ch 2 — Introduction to DSPy (notes)

Source: `docs/book/chapters/ch02.md`.

## 5 abstractions
LM → Signature → Module → Evaluation (dataset + metric) → Optimizer.
Workflow: (1) one Signature for the whole task; (2) end-to-end eval + optimizer; (3) if still failing, split into smaller Signatures in a module, keep the original end-to-end eval, optimize parts or whole.

## LM
```python
lm = dspy.LM('openai/gpt-5.6-luna', api_key=os.getenv('OPENAI_API_KEY'), temperature=1, max_tokens=16000)
dspy.configure(lm=lm)   # global default
lm("Hello")             # direct call
```
- OpenAI reasoning models need `temperature=1`, `max_tokens>=16000` in DSPy, else error.
- Provider swap = change string: `anthropic/...`, `gemini/...`, `openrouter/...`. No prompt rewrite.
- Dropbox moved its relevance judge o3 → cheaper open-weight model, keeping task+data+metric fixed. Shopify ~550x cost reduction.

## Signatures (the "glue")
```python
class BillingDecision(dspy.Signature):
    """Apply the billing policy to a customer request."""      # docstring = initial instruction
    request: str = dspy.InputField(desc="The customer's billing request")
    policy: str = dspy.InputField(desc="The billing policy to apply")
    decision: Literal["approve", "deny", "escalate"] = dspy.OutputField(desc="How the request should be handled")
```
- Docstring + field names + types + `desc` all become the prompt. Instructions kept separate from fields so optimizer can swap instructions.
- Generated prompt uses `[[ ## field ## ]]` markers; field defs at top, objective at bottom (anti lost-in-middle). Adapter can change this (ch7).
- Types: `str`, `Literal[...]`, `list[str]`, Pydantic models. Uses provider structured output when available, falls back to parsing.
- Pass **policy as an input field**, not hardcoded in the prompt → policy is data.
- Benefits: IDE/type checking, clearer for coding assistants, validation, parsing, retries. Signature = contract.

## Modules
- `dspy.Predict(Sig)` — primitive under everything.
- `dspy.ChainOfThought(Sig)` — adds `reasoning` output before the answer; same Signature.
- `dspy.ReAct(signature=Sig, tools=[fn], max_iters=N)` — Thought→Action→Observation loop; tool = plain Python function with docstring + type hints; built-in retries on failed tool calls; `result.trajectory` = dict `thought_i/tool_name_i/tool_args_i/observation_i`.
- **Stacking / routing** (core pattern for us):
```python
class RouteBillingRequest(dspy.Signature):
    request: str = dspy.InputField()
    path: Literal["policy_only", "account_lookup"] = dspy.OutputField()

class BillingCopilot(dspy.Module):
    def __init__(self):
        super().__init__()
        self.router = dspy.Predict(RouteBillingRequest)
        self.policy_only = dspy.ChainOfThought(BillingDecision)
        self.account_lookup = dspy.ReAct(BillingDecision, tools=[lookup_account], max_iters=2)
    def forward(self, request, policy):
        route = self.router(request=request)
        if route.path == "account_lookup":
            return self.account_lookup(request=request, policy=policy)
        return self.policy_only(request=request, policy=policy)
```
  Each path gets only the context/tools it needs. Avoids putting full policy + history + all tools in one prompt.
- `dspy.RLM(Sig, sub_lm=small_lm, max_iters=8, max_llm_calls=4)` — long input kept as a variable in a code sandbox (Deno); model searches/slices it, calls sub-LM on excerpts. Return `evidence: list[str]` with decision. Experimental, slow; use cheap `sub_lm` and caps. Use only when input too large AND no fixed pipeline possible.

## Evaluation
- Dataset = `dspy.Example(...).with_inputs("request","policy")`. Author prefers plain dicts → list comprehension into Examples.
- Metric signature: `def metric(example, prediction, trace=None, pred_name=None, pred_trace=None)` → bool or float 0–1. Partial credit allowed (e.g. 1/3 each for decision, amount, route).
- `dspy.Evaluate(devset=..., metric=..., num_threads=..., display_progress=True, display_table=2)`; `evaluator(program).score` is a %.
- Always run a **baseline** before optimizing.
- Splits: trainset / valset (=devset) / optional testset. Seeded shuffle. **<200 examples → 50/50 train/val; ≥200 → 80/20.** Make valset big enough that a score gain isn't noise (GEPA author advice). GEPA can run trainset only (reuses as val).

## Optimizers
```python
optimizer = dspy.GEPA(metric=decision_match, reflection_lm=strong_lm, max_full_evals=3)
optimized = optimizer.compile(program, trainset=trainset, valset=valset)
```
- Strong `reflection_lm` used only during optimization; deployed program runs on the cheap global LM.
- GEPA loop: seed → baseline on val → pick candidate from Pareto frontier → minibatch (~3) with traces → reflective feedback → mutate prompt → accept if minibatch improves → full val eval → update frontier/merge → repeat.
- Budget = `max_full_evals × (len(trainset)+len(valset))` metric calls (40+40, 3 → 240) + reflection calls. Start small.
- `max_full_evals=1` already gives human-level prompts. Can re-optimize an optimized program.
- Optimizers amplify quality; can't fix broken Signatures, wrong metric, garbage data.

## Philosophy (Khattab's 5 bets)
Information flow is key · LLM calls = functional & structured · inference strategies = polymorphic modules · spec decoupled from learning paradigm (prompt opt / RL) · natural-language optimization is powerful. Bitter lesson: you can skip engineering, never specification.

## When NOT to use DSPy
One-off tasks; one simple prompt with nothing to optimize; team locked into another framework (then optimize in DSPy and **export the prompt**, ch10). Rule: innovate with what you know, use DSPy when scaling/optimizing.

## Author's practice
Spends time on examples + metrics, not prompts. Voter personas: SIMBA brought 40-pt gap to 2 pts. "You cannot guess which approach will win. You have to test."
