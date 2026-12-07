# Ch 11 — Data Analysis for Traces (notes)

Source: `docs/evals-book/chapters/ch11.md`. Short chapter; applies a data-analysis (EDA) mindset to traces. Directly about how *I* (Claude Code) should help the user analyze ShopEasy traces.

## EDA → hypotheses, not conclusions
- Tukey's EDA = poke at data to *generate* hypotheses (vs confirmatory analysis). Error analysis is a form of EDA.
- ⚠ **A cluster (or correlation, bar chart) is not a failure mode.** It's a prompt to go read traces: rough hypothesis → pick slice → read → sharpen or drop. Expect to drop most first tries.

## Clustering
- Read a few representatives per cluster; ask what differences suggest.
- Finding nothing is information: embedding doesn't capture the variation, or it's not the dominant axis. Book example: clustering **queries** gave obvious feature groups; clustering the **final outputs** found a group of emails that open with a long apology (a missed tone issue). → **Cluster outputs, not only inputs.**

## Beyond clustering: per-trace metrics
Metrics: turns, latency, tool calls, input/output tokens, sentiment, user segment, time of day.
- **Distribution plots** (histogram/box): unimodal / **bimodal (two groups or two failure modes mixed → split and read each)** / long-tailed.
- **Cross-tab metadata × outcome** (thumbs-down by persona, version, time of day, session length).
- **Correlations** (tool calls vs latency, tool calls vs thumbs-down).
- **Filter a slice and read 20 back to back** (concentrated batch reveals patterns).
- **Outliers**: IQR rule (below Q1 − 1.5·IQR or above Q3 + 1.5·IQR; robust to skew) or top/bottom 1% (fixed number to read).

## Confirming a pattern (lightweight protocol)
1. Read **20 traces** from the candidate cluster.
2. Write a **testable criterion** ("agent misreads a neighborhood name as a city name").
3. Holds for **70–80%** of the cluster → real failure mode, add to taxonomy; else cluster too heterogeneous → split/re-examine.
- LLM-extracted features for clustering → **validate extraction on a small hand-labeled set; < 90% accuracy → don't trust**, fall back to rule-based extraction or manual labels.

## Semantic search to expand a known failure
- Seed with a bad trace → nearest neighbors; or embed a **natural-language description** of the pattern.
- Caveat: embedding similarity ≠ your similarity (shared topic words). If you have labels, **measure the search's precision/recall** and tune threshold/model.
- Workaround: LLM extracts **application-specific features** per trace (did it book? mention a conflict? hedge?) → embed features/short summary instead of raw trace. Agent can propose features from a few examples.

## Using AI coding assistants (Claude Code / Codex)
- Setup: traces file (JSON/JSONL) + description of the app and fields + app code in a working dir → ask for plots, regex/rubric drafts from examples, cluster summaries, direct pattern search.
- Ask for **many charts at once**, read only the interesting ones.
- Direct search in the agent's context works if traces fit (a few thousand short ones); beyond that → embeddings/index.
- ⚠ **Never ask the agent *why* traces fail and accept the answer**: plausible, confident, maybe wrong. Every causal claim is a hypothesis → **change one variable and compare failure rate on the golden set before/after**.
- **Use AI to find, summarize, search, plot — not to do the analysis.**

## Pitfalls
- Cluster labels as ground truth.
- **Confounders**: >5 tool calls fail more → maybe complex queries need more calls *and* are harder. **Stratify by likely confounders** (complexity, segment, time) and check the pattern holds within each stratum.
- AI explanations as conclusions.
- Only unusual slices → **always include a random sample** to calibrate.
