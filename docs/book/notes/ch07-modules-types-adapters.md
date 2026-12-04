# Ch 7 — Custom Modules, Types, and Adapters (notes)

Source: `docs/book/chapters/ch07.md`. "If optimization fails after a few runs it's a module problem." Modules = inference strategies (ways to spend tokens). Polymorphic: same Signature, data, metric; only strategy changes.

## 10 built-in modules
| Module | Use | Cost | Key param |
|---|---|---|---|
| Predict | default | 1x | `config={}` |
| ChainOfThought | reasoning/judgment | 1x | `rationale_field` |
| BestOfN | retry w/ reward fn, early stop | ≤Nx | `threshold` |
| Refine | guided retry w/ auto feedback | ≤2Nx | reward_fn |
| MultiChainComparison | compare M paths, no reward fn | M+1 | `M` |
| ReAct | tools | variable | `max_iters` (default 20) |
| ProgramOfThought | code exec for math/data | 1–3x | `max_iters`=3 |
| CodeAct | code that calls tools | variable | `max_iters` |
| RLM | long context in REPL | variable | `sub_lm` |
| Flex | GEPA rewrites module implementation | 1x→var | `max_predictor_calls` |

- `ChainOfThought("symptoms: str -> urgency: str", rationale_field=dspy.OutputField(desc="..."))` → custom reasoning description; still `result.reasoning`.
- **BestOfN**: `reward_fn(args, pred) -> float`, `N`, `threshold`, `fail_count` (default N). Uses temperature 1.0 + different `rollout_id` each attempt.
- `dspy.Assert`/`dspy.Suggest` **removed in 2.6** → use BestOfN/Refine.
- **Refine** (author's most-used when no time to optimize): same API as BestOfN; on failure an internal `OfferFeedback` Signature inspects code, modules, trajectory, reward fn → per-module blame + advice injected as hint on next retry. Reward fn returns plain float.
- **MultiChainComparison**: `attempts = cot(..., config={"n": 3, "temperature": 1.0})`; `dspy.MultiChainComparison(sig, M=3)(attempts.completions, **inputs)`; M must equal number of completions. Can pick a better minority answer.
- **ReAct details**: auto-adds a `finish` tool; final output extracted by a separate ChainOfThought; tools = functions, callables, or `dspy.Tool`; descriptions from **docstrings** (write good ones); **auto-truncates trajectory on context overflow** (override `truncate_trajectory`).
- **ProgramOfThought**: 3 internal CoT modules (`code_generate`, `code_regenerate` on error, `generate_output`). Deno + Pyodide sandbox: stdlib + some packages (NumPy), no host FS/env/network by default (custom `PythonInterpreter` can allow).
- **CodeAct**: subclasses ReAct + ProgramOfThought; tools must be plain functions (injected into sandbox); avoids verbose tool outputs filling context.
- **RLM**: REPL with context as variables; built-ins `llm_query(prompt)`, `llm_query_batched(prompts)`, `SUBMIT(output)`. Oolong trec_coarse: RLM gpt-5-mini > 2x single gpt-5 at similar cost. Experimental until DSPy 3.4 (Sept 2026); pin version; one interpreter per call. Useful to learn a decomposition, then hard-code it.
- **Flex** (3.3.0, experimental): starts as Predict (or RLM with tools); GEPA rewrites full implementation; `optimized.module_src`; sandboxed; use when structure, not instructions, is the bottleneck.
- Advice: start Predict/CoT; escalate: BestOfN (nondeterministic) → Refine (systematic errors) → multistage pipeline (decomposition). Read the module source — they're simple.

## Composition = just Python (`dspy.Module`, `__init__`, `forward`)
1. **Sequential pipeline** (classify → explain).
2. **Conditional branching** (router → simple Predict vs complex CoT).
3. **Wrapping** (BestOfN around a classifier to enforce valid labels).
4. **Per-module model assignment**: `self.extract.set_lm(dspy.LM("openai/gpt-5.6-luna"))`, `self.analyze.set_lm(dspy.LM("openai/gpt-5.6-sol"))`.
5. **Self-refinement loop** (draft → critique score → revise, max 3, break at ≥0.9).
- Naming: modules as products, Signatures as tasks.
- Optimizers see every nested `Predict`. BootstrapFewShot per predictor; MIPROv2 credit assignment across modules.

## Custom module example: Verbalized Sampling
Pydantic `Candidate(text, probability)`; Signature with `k` input and `candidates: list[Candidate]`; forward sorts by probability. 1.6–2.1x diversity. Pattern: Signature for the work + forward to run it.

## Helpers
- `dspy.majority(result.completions, field=..., normalize=fn)` — self-consistency; default normalization lowercases, strips punctuation/articles. `config={"n": N}` = N completions in one request.
- `dspy.Parallel(num_threads=5, max_errors=2)(exec_pairs)` with `(module, Example)` pairs; `return_failed_examples=True`. `module.batch(examples, num_threads=5)`. Saves time not money.

## Multimodal types (subclass `dspy.Type` ⊂ pydantic)
- `dspy.Image(url|path|PIL|bytes|data URI)`, `dspy.Image.from_path`. → OpenAI `image_url` block.
- **`dspy.Audio.from_file("x.wav")`, `.from_url`, `.from_array(arr, sampling_rate=16000)`** → `{"type":"input_audio","input_audio":{"data":..., "format":"wav"}}`. Not all models support audio; author uses Gemini for multimodal.
- Custom type: implement `format()` returning provider content blocks (Video example: Gemini via LiteLLM expects video under `image_url`).

## Adapters
- **ChatAdapter** (default): `[[ ## field ## ]]`; falls back to JSONAdapter on parse failure. `dspy.inspect_history(n=1)`.
- **JSONAdapter**: `dspy.configure(lm=lm, adapter=dspy.JSONAdapter())`; uses provider Structured Outputs/JSON mode; must be set explicitly for Pydantic outputs; token-inefficient, maybe less creative.
- **XMLAdapter**: `<field>…</field>`; ~100 lines.
- **TwoStepAdapter(extraction_model=cheap_lm)**: main (reasoning) LM answers free-form, cheap LM extracts fields. Good for reasoning models and creative outputs.
- Custom adapter: subclass `ChatAdapter` (override `format_field_with_value`, `user_message_output_requirements`, `parse`) or `Adapter` for full control. Example MarkdownAdapter.
- Format choice matters little now; evidence of lift is thin.

## For ShopEasy
- Router: Predict with `Literal` output; specialists: ReAct with scoped tools + good docstrings; refund check: CoT; summary: sequential pipeline + self-refinement offline.
- **Per-module LM assignment**: tiny/fast model for router & speaking-style, stronger for refund reasoning.
- `dspy.Parallel` for after-call jobs (summary, grading, ticket) concurrently.
- Refine with reward = code speaking-checks (no lists/markdown, ≤N words, no competitor) — but costs a retry; consider only on failure path.
- ProgramOfThought/CodeAct for the manager analytics agent ("Code as Action") instead of a custom Docker sandbox (Deno/Pyodide sandbox, no FS/network).
- `dspy.Audio` exists, but our STT→text pipeline keeps text Signatures (cheaper, provider-agnostic).
