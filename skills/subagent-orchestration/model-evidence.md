# Model evidence ledger

Volatile, dated evidence consumed by `model-routing.md` §12. This file is **data, not policy**. The routing algorithm, quality floors, cost lanes, and qualification gates live in `model-routing.md`. Prices below are availability and cost facts from Cursor's published pricing page. They are not quality evidence, and they are not this account's bill.

Binding rules (from §12.8):

- **No permanent roster.** Records exist only for slugs observed in a live `Task`-schema / catalog snapshot. The snapshot below is what was visible at the last review. Execution re-discovers the roster and ignores a record whose slug is no longer accepted.
- **No provider preference.** Provider identity is never a ranking factor. Quality entries cite independent, dated, harness-comparable public evaluations only.
- **Tier attributes are not quality.** Speed tier (`standard` or `fast`) and reasoning effort describe the variant. A fast or higher-effort variant keeps its family's quality tier and takes a higher cost class, unless a dated independent evaluation shows the variant is actually stronger.
- **Expiry is enforced.** Every record expires ≤ 30 days after review, or immediately on a roster, alias, price, benchmark-version, or methodology change. An expired record disqualifies its model until refreshed.
- **Uncertainty is first-class.** One benchmark is one dimension. A score inside the same confidence cluster does not outrank another. Missing evidence means unqualified, not average.

## Ledger status

- **Reviewed:** 2026-10-27
- **Expires:** 2026-11-26 (or earlier on any §12.8 trigger)
- **Roster snapshot source:** parent `Task` tool schema, observed 2026-10-27. Snapshot, not canonical. `inherit` is not a model and has no record.
- **Snapshot slugs:** `claude-fable-5-1-thinking-high`, `claude-opus-5-5-medium-fast`, `claude-opus-5-thinking-high`, `claude-sonnet-5-5-high`, `gemini-4-argon-high`, `grok-4.7-xhigh-fast`, `kimi-k3-max`, `muse-wonder-1.0-high`
- **Price source:** [Cursor models & pricing](https://cursor.com/docs/models-and-pricing.md), read 2026-10-27. Prices are USD per 1M tokens (input / output). On Teams and Enterprise, eligible third-party models also pay a Cursor Token Rate of $0.25 per 1M tokens; Cursor's own models (Grok, Composer) do not. Individual plans do not pay that rate.
- **Terminal source:** [Vals AI Terminal-Bench 2.1, archived, as mirrored by Ridge](https://www.ridgebench.com/benchmarks/terminal-bench), read 2026-10-27. Vals moved its index to Terminal-Bench 4.0 on 2026-09-25, so this board does not score models released after late September 2026. Terminus 2 harness. 25 ranked rows. Median of that board is rank 13 (Grok 4.6 at 78.28%). The leading cluster on that board is ranks 1–7 (87.64% down to 83.15%). This is one dimension. It is not a full quality rank.
- **Cost class,** from the published input price of the variant, for ranking only: **medium** under $3, **high** from $3 to under $10, **premium** $10 or more. A fast multiplier that the pricing page does not state is not invented.

## Approved benchmark sources (quality evidence)

Only these source classes may qualify a model, and every citation must be dated:

| Source | Dimension it evidences | Appraisal notes |
| --- | --- | --- |
| [Terminal-Bench 2.1](https://artificialanalysis.ai/evaluations/terminalbench-v2-1) (Vals archive via Ridge, above) | Terminal / agentic tool use | Independent harness. Archived 2026-09-25. Do not treat it as a current Terminal-Bench 4.0 score. |
| [LiveCodeBench](https://livecodebench.github.io/) | Algorithmic coding, self-repair | Not re-scored in this review. Absence here is not a score. |
| [Artificial Analysis](https://artificialanalysis.ai/methodology/intelligence-benchmarking) — task-relevant components | Reasoning, long-context, instruction following, hallucination rate | Use per-dimension components, never the composite headline alone. The Grok 4.7 note below is one article, one evaluator. |

## Contamination / exclusion register

| Benchmark family | Status (as of 2026-10-27) | Consequence |
| --- | --- | --- |
| SWE-bench Verified | Retracted Feb 2026 (contamination). No rehabilitation found in this review. | Headline scores never qualify a model |
| SWE-bench Pro | Recommendation retracted Jul 2026 (audit: ~30% broken tasks). No rehabilitation found in this review. | Same exclusion |
| Vendor launch charts / model cards | Self-reported | Never quality evidence; price, context, and availability only |

## Model evidence records

### `claude-sonnet-5-5-high`

- **Family price (Claude Sonnet 5.5):** $2 / $10. Cache read $0.10. Up to 1M context at the same per-token rates.
- **Tier attributes:** speed `standard` (the slug is not a fast variant). Reasoning effort `high`.
- **Cost class:** medium.
- **Terminal (Vals 2.1 archive):** 83.15%, tied rank 6 of 25. Inside the leading cluster of that board. Single dimension.
- **Qualification note:** the cheapest standard-speed slug in this snapshot that sits in that leading cluster. Effort on the slug is high, not medium. Per-token price does not rise with effort; output volume can. Prefer a medium-effort slug when the live schema offers one.

### `claude-opus-5-5-medium-fast`

- **Family price (Claude Opus 5.5):** $4 / $20. Cache read $0.20. The pricing page names fast mode (`claude-opus-5-5-fast`) and does **not** publish a separate fast rate for Opus 5.5. Do not assume a multiplier.
- **Tier attributes:** speed `fast`. Reasoning effort `medium`.
- **Cost class:** high for the published family rate. The fast variant may cost more; that amount is unpublished.
- **Terminal (Vals 2.1 archive):** family score 87.64%, rank 1 of 25. Leading cluster. The row is not labelled as the fast variant, so the fast slug inherits the family tier under §12.1 until a variant-specific run exists.
- **Qualification note:** strongest terminal score in this snapshot, and a fast speed tier. The tie-break in §12.4 prefers a standard-speed slug that clears the same floor. This snapshot did not list a non-fast Opus 5.5 slug.

### `claude-opus-5-thinking-high`

- **Family price (Claude Opus 5):** $5 / $25. Cache read $0.50.
- **Tier attributes:** speed `standard`. Reasoning effort `high`.
- **Cost class:** high.
- **Terminal (Vals 2.1 archive):** 84.64%, rank 5 of 25. Leading cluster.
- **Qualification note:** on this one board, Opus 5.5 scores higher at a lower published list price. Opus 5.5's Task slug in this snapshot is the fast variant, whose fast premium is unpublished, so this standard-speed slug can still win the tie-break.

### `claude-fable-5-1-thinking-high`

- **Family price (Claude Fable 5.1):** $10 / $50. Cache read $0.25. The pricing page describes it as about 2.5× Claude Opus 5.5 on input and output.
- **Tier attributes:** speed `standard`. Reasoning effort `high`.
- **Cost class:** premium.
- **Terminal (Vals 2.1 archive):** 85.02%, rank 4 of 25. Leading cluster, not ahead of Opus 5.5 on this board.
- **Availability, not quality:** the pricing page says harm-prevention guardrail trips are routed to Claude Opus, and Enterprise / Privacy Mode needs a data-retention approval.
- **Qualification note:** same terminal cluster as cheaper models in this snapshot. It does not win once the floor is met. Escalation candidate only, with the reason recorded.

### `grok-4.7-xhigh-fast`

- **Variant price (Grok 4.7 Fast):** $4 / $12. Cache read $1. That is 2× the standard Grok 4.7 rate of $2 / $6. Long context above 256k is billed higher; see the pricing page. No Cursor Token Rate.
- **Tier attributes:** speed `fast`. Reasoning effort `xhigh`.
- **Cost class:** high, and both tier attributes are premium attributes in `hooks/cost_guard.config.json`.
- **Terminal (Vals 2.1 archive):** 73.41%, rank 18 of 25. Below the median of that board. Does not clear Q1 on the terminal dimension.
- **Knowledge work (Artificial Analysis, [Benchmarking Grok 4.7](https://artificialanalysis.ai/articles/benchmarking-grok-4-7), 2026-09-21):** evaluated at xhigh. The article reports gains over Grok 4.6 on agentic knowledge work and on the Coding Agent Index, with about 81k output tokens per Intelligence Index task against about 36k for Grok 4.6 (high). One evaluator, at extra-high effort, and the token use is part of the cost.
- **Qualification note:** not a default. Premium tier, and the terminal score does not clear the median. The knowledge-work result does not by itself establish a higher floor.

### `kimi-k3-max`

- **Family price (Kimi K3):** $3 / $15. Cache read $0.30. Up to 1M context at the same per-token rates.
- **Tier attributes:** speed `standard`. Reasoning effort `max`.
- **Cost class:** high. Effort `max` is a premium attribute in the cost-guard config.
- **Terminal (Vals 2.1 archive):** 80.9%, rank 9 of 25. Above the median, outside the leading cluster. Q1 on this dimension only, not Q2.
- **Qualification note:** do not start here for explore or implement while a cheaper leading-cluster slug clears the floor. Maximum effort needs a recorded failed check (`model-routing.md` §12.10).

### `gemini-4-argon-high`

- **Family price (Gemini 4 Argon):** $2 / $10. Cache read $0.10.
- **Tier attributes:** speed `standard`. Reasoning effort `high`.
- **Cost class:** medium.
- **Quality:** no row on the Vals Terminal-Bench 2.1 archive, and this review did not find another dated independent score that maps to this slug. **Unqualified** until that evidence exists. Price is not quality.

### `muse-wonder-1.0-high`

- **Family price (Muse Wonder):** $4 / $20. Cache read $0.20. Up to 1M context in Max Mode at the same per-token rates.
- **Tier attributes:** speed `standard`. Reasoning effort `high`.
- **Cost class:** high.
- **Quality:** no row for Muse Wonder on the Vals archive. Muse Spark 1.3 is a different model and is not used as a proxy. **Unqualified** until a dated independent score maps to this slug.

## Refresh procedure

1. Re-discover the live roster (current `Task` schema / catalog). Prune records for vanished slugs. Add an unqualified stub ("no evidence yet") for each new slug.
2. Re-read the approved benchmark sources. Re-derive each capability note with a fresh date. Anything not re-derived is expired.
3. Re-read the Cursor pricing page. Update prices, promotions, token-rate rules, and cost classes with the read date. If a fast-mode multiplier is not published, write that it is unpublished. Do not fill it in.
4. When a family adds a fast or higher-effort variant, record the family's quality tier and a higher cost class, unless a dated independent run shows the variant is stronger.
5. Update the contamination register (new retractions, new exclusions, rehabilitated benchmarks).
6. Bump **Reviewed** and **Expires**.

## Review log

- **2026-10-27** — Roster replaced with the Task snapshot from this date. Prices re-read from the Cursor pricing page. Terminal notes taken from the Vals 2.1 archive (Ridge). Grok 4.7 knowledge-work note taken from Artificial Analysis, 2026-09-21. Slugs from the 2026-07-21 snapshot that are not in this roster were pruned. Gemini 4 Argon and Muse Wonder left unqualified on purpose.
- **2026-07-21** — Initial ledger. Superseded. Those slugs are not evidence for the current roster.
