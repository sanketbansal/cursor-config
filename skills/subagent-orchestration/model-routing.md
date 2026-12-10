# Model routing

Canonical §12 procedure. Load this file when choosing or justifying a model, writing a routing card, or refreshing the evidence ledger. Do not load it for a read-only look-up. The orchestration skill points here; this file is the contract.

## §12 Model routing — quality floor first, then lowest expected token cost

Every dispatched node gets a **routed model**, chosen per todo at dispatch time — never inherited from a permanent per-agent pin and never defaulted to the most expensive model "to be safe". The routing objective is fixed: **enforce a task-specific quality floor first, then minimize expected token cost among the qualified candidates.** Latency is a gate only when the user supplies a limit; it never silently overrides the cost objective. This section is the canonical owner of the routing procedure; `~/.cursor/rules/plan-orchestration.mdc` requires plans to apply it, and the evidence that feeds it lives in the sibling ledger at `model-evidence.md` (same directory as this skill).

Two non-negotiables, mirroring the top of this skill:

1. **Never hard-code a model roster.** The candidate set is the intersection of (a) the model IDs the live `Task` tool schema / current Cursor catalog accepts *right now* and (b) fresh evidence records in `model-evidence.md`. Any slug list written in a plan or in the ledger is a dated snapshot, never canonical. Execution re-discovers the roster at dispatch time.
2. **Never let provider identity, novelty, or price affect quality rank.** Quality comes only from dated, independent, harness-comparable public evidence. A brand-new model with no independent evidence is *unqualified*, not "probably great". First-party / included-usage pricing advantages may improve a model's **cost** rank, never its **quality** rank.

### §12.1 Contracts

The routing stage works with four prose/YAML contracts. They are working vocabulary for plans and dispatch annotations, not executable schemas.

- **ModelCatalogSnapshot** — discovery timestamp + the explicit model slugs the current `Task` schema accepts. Source: the live schema only. Cached per task; re-discovered next task.
- **DispatchRequirement** — per ready node: todo ID + executor role; `backend: claude | cursor` (SKILL.md §4.5); task family + difficulty; cost lane (§12.10); risk/reversibility class; quality floor (Q1–Q4, §12.3); required tool / modality / context capabilities; estimated input & output token bands; any user-supplied latency or spend constraint.
- **ModelEvidenceRecord** — one per model slug in `model-evidence.md`: exact live slug + documented aliases; benchmark source, version, evaluation date, harness, evaluator; per-dimension scores with uncertainty; contamination / comparability appraisal; context & tool capability; tier attributes (speed tier: standard or fast; reasoning effort); current price or ordinal cost class; evidence expiry date. A fast or higher-effort variant of a family keeps that family's quality tier and takes a higher cost class, unless independent evidence says the variant is actually stronger.
- **RoutingDecision** — recorded per dispatch: qualified and rejected candidates with reasons; requested model + expected-cost rank; planned escalation candidate; evidence "as of" date; resolution status `requested` / `resolved` / `served-unverified`; validation or fallback reason when applicable.

### §12.2 Task-family classification

Classify the **todo**, not merely the subagent — the same agent can carry todos of different families. Families and their primary capability dimensions:

- **Repository exploration** — retrieval, long-context fidelity, tool use.
- **Requirements & documentation** — instruction following, factuality, structured writing.
- **Architecture & research** — deep reasoning, long-context synthesis, non-hallucination.
- **Implementation** — agentic coding, terminal use, self-repair, test completion.
- **Debugging** — fault localization, causal reasoning, tool use, repair.
- **Review / security / QA** — defect detection, adversarial reasoning, non-hallucination.
- **DevOps** — terminal execution, configuration reasoning, partial-failure awareness.
- **UX / multimodal** — multimodal support where required, instruction following, structured synthesis.
- **Relay / offload** — thin Cursor transport that only probes Claude, writes an offload brief path, shells to `claude-code.runner.sh`, and returns the envelope. Primary dimensions: instruction following, tool use. **Never** load the offloaded role prompt into Cursor context. Floor **Q1** always. Used only when SKILL.md §4.5 assigns `backend: claude` and the executor vehicle is `claude-code`.

A mixed todo takes the **highest** floor of its constituent families. When two halves of a todo need incompatible capability profiles, split the todo; never average. When `backend: claude`, the Cursor-side Task is classified as **Relay / offload** (Q1); the role's own quality floor applies inside Claude Code (runner model / effort), not to the Cursor transport model.

### §12.3 Quality floors (Q1–Q4)

Floors are ordinal and derived from dated public leaderboard **distributions**, never from provider claims:

- **Q1 — routine.** At least the public-leaderboard median on the primary dimension. Default for routine, reversible, locally-validated work.
- **Q2 — substantive.** Top quartile on the primary dimension; no relevant secondary dimension below median. Default for non-trivial design, implementation, or diagnosis.
- **Q3 — complex / high-risk.** Statistically within the leading confidence cluster on the primary dimension; top quartile on secondaries. Default for cross-module, security-sensitive, deployment, or hard partial-failure work.
- **Q4 — frontier-critical.** Strongest credible evidence across ≥ 2 relevant benchmark families. Only for regulated, irreversible, or explicitly frontier-quality work — and always paired with the existing human checkpoint.

A candidate **qualifies** only when *all* of these hold: its exact slug is in the live roster; its evidence is fresh (§12.8) and maps unambiguously to that slug; required tools / modality / context fit; every non-compensable gate clears; any user-supplied latency or cost ceiling is met. **Missing evidence means unqualified — not "assume average".**

### §12.4 Routing algorithm

For each ready graph node:

1. Build the `DispatchRequirement` (family, floor, gates, token bands).
2. Intersect the live roster with fresh `ModelEvidenceRecord`s.
3. Apply the qualification gates (§12.3).
4. Estimate each qualified candidate's **expected token cost**: `initial token-cost band + evidence-derived failure band × cost of one escalation`.
5. Select the minimum expected-cost candidate.
6. Break ties by: standard speed tier over fast → lower reasoning effort → lower evidence uncertainty → stronger primary-dimension score → lower expected output-token use → stable lexical slug order (determinism).
7. Dispatch with an explicit `model=<slug>` on the `Task` call.
8. Record the `RoutingDecision` in the plan / transcript (§12.9).

Once this deterministic policy is approved for a task, individual routing decisions do **not** trigger an `AskQuestion` per dispatch — the ask-don't-assume rule is satisfied by the approved policy. Questions remain for missing constraints that materially change scope or compliance (no qualified candidate, floor relaxation, spend ceiling).

### §12.5 Escalation cascade — validation-driven, never speculative

- Start with the **cheapest** model that clears the floor. Validate the artefact with the todo's normal deterministic gate (tests / lint / type-check for code; mandatory-outline completeness for documents; dated-citation discipline for research; failure/consistency coverage for architecture; deterministically-detectable violations for reviews).
- On a capability-related validation failure, escalate **once**: pick the next-cheapest qualified candidate that is stronger on the failed dimension. Pass the original inputs, the persisted artefact, and concise failure evidence.
- Maximum **one** automatic escalation per node; a second failure follows the §7 stall policy (surface to the user).
- **No speculative best-of-N** and no parallel duplicate dispatches of the same todo on different models, unless the user explicitly asks for comparative attempts.
- **Checkpoint resumes stay on the same model** — `Task(resume=…)` cannot change models, and a checkpoint is not a failure. The §7 "never start fresh" rule carries exactly one narrow exception: a **recorded post-validation model escalation** (or a user-chosen recovery from a `kind: blocked` checkpoint) is a fresh dispatch with an explicit handoff of the persisted artefact + failure evidence. That exception never applies to an ordinary question checkpoint.

### §12.6 Context & token budgeting

Each dispatch annotation carries: an estimated context band (small / medium / large / near-limit); an input reserve for upstream artefacts; an output reserve sized to the artefact type; the one-escalation cap; and the aggregate fanout token band when multiple nodes are concurrently ready (each subagent has independent context — N parallel nodes ≈ N× the tokens of one).

- A model is **disqualified** when estimated prompt + output reserve exceeds its documented context capability.
- Pass paths to persisted artefacts instead of inlining full upstream documents (`artefact-lifecycle.md` already requires file-backed artefacts).
- `Task` exposes no hard token-budget parameter, so context is managed through prompt scope, bounded sections (`artefact-lifecycle.md`), and context-fit disqualification. There is no tool-call cap.

### §12.7 Availability & fallback

- **Observably unsupported / unavailable model** → try the next-cheapest already-qualified candidate once, then §7 stall policy.
- **No qualified candidate at all** → `AskQuestion`: relax the floor, change account/availability constraints, or permit `inherit` / Auto with an explicitly unverified floor. Never lower the floor silently.
- **Silent platform fallback.** Cursor may substitute a compatible model for an explicit request (admin block, plan limitation, legacy Max Mode) without surfacing the served model. Enforcement is therefore **policy-time**: the floor is enforced for the *requested* model; when the served model cannot be confirmed, the dispatch is recorded `served-unverified` and the parent never claims the served model met the floor. If Cursor surfaces model resolution, compare the served model against the qualification set and treat a non-qualified serve as a validation failure.
- Agent frontmatter stays `model: inherit` (portable manual invocation; no stale pins); routed orchestration always passes the explicit `model=` per dispatch.

### §12.8 Evidence policy — `model-evidence.md`

The sibling ledger holds the volatile data this section consumes. Its rules:

- **Independent, dated, harness-comparable public evaluations only** for quality (e.g. terminal-agentic benchmarks, live contamination-resistant coding benchmarks, task-relevant component scores of reputable independent evaluators — never a vendor's own headline number, and never a composite that hides the task-relevant dimension). Provider documentation may establish **price, context size, and availability — never quality**.
- **Contaminated or retracted benchmarks do not qualify a model.** As of the ledger's last review, fixed SWE-bench headline family scores are in this category; the ledger records the appraisal.
- **Freshness:** every record carries an expiry (≤ 30 days from review). Refresh immediately when the live roster, a slug alias, pricing, a benchmark version, or an evaluator methodology changes. Expired evidence disqualifies the model until refreshed.
- **Uncertainty is first-class:** scores carry their confidence context; small score differences inside one confidence cluster do not rank candidates — the tie-breakers in §12.4 do.
- **No permanent roster and no provider preference** may ever be written into the ledger. Records exist only for slugs observed in a live roster snapshot, and dead records are pruned on review.

### §12.9 Observability without a telemetry store

Audit uses existing surfaces only — no event files, databases, or append-only runtime logs:

- The plan's Orchestration workflow carries a **routing card** per dispatched todo (§10 item 9).
- The `Task` prompt states the requested model and one-line route rationale.
- The transcript is the session audit trail; the parent's completion summary lists per node: requested model, escalation (if any), validation result, evidence date, and resolution status.

### §12.10 Cost lanes

A lane names a quality floor. It does not name a model, and it does not set a tool-call cap. Resolution stays §12.4: live roster ∩ fresh ledger records, then the cheapest qualified candidate, with the §12.4 tie-break preferring the standard speed tier and lower reasoning effort.

- **explore** — repository exploration, requirements and documentation, read-only root-cause analysis, ticket read-through. Floor Q1.
- **implement** — implementation, debugging, routine review, routine DevOps. Floor Q2.
- **high-risk** — payment correctness, security, design sign-off, and architecture that commits the system. Floor Q3. Do not raise effort or switch to a fast speed tier until a check has failed and the reason is written in the chat.
- **relay** — Cursor-side Claude offload transport only (`backend: claude` via `claude-code`). Floor Q1. Prefer the cheapest qualified standard-tier model. Role quality runs on Claude Code, not on this Cursor Task.

A mixed todo takes the higher lane. Escalation stays §12.5: one step, after a failed validation, with the reason recorded. A fast speed tier or an effort above medium is an escalation target, not a starting point, unless a person is waiting on a live reply.

**inherit.** A `Task` call without `model=` uses the parent session's model. Pass `inherit` only when that model is already the lane's resolved slug. Otherwise pass the resolved slug, so a premium parent default does not leak into every dispatch.

**Fan-out.** Each subagent has its own context, so N parallel dispatches cost about N times one. Do not dispatch duplicates. Pass paths to persisted artefacts, never pasted transcripts or documents (`artefact-lifecycle.md`). Do not stop the parent session because of a tool-call count.
