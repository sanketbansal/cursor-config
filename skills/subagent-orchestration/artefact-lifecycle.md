# §11 Artefact authoring & persistence lifecycle

Canonical contract for document-producing subagents. Load this file when authoring or persisting an artefact. Do not load it for a read-only look-up. The orchestration skill points here; this file is the contract.

Document-producing subagents (`product-manager`, `principal-engineer`, `staff-engineer`, `ai-engineer`, `dev-ops` in its Phase-1 plan, `qa-engineer` for its test-plan and qa-report, `code-reviewer` for its review-report) used to emit their whole artefact as chat output and re-render the growing document at every checkpoint. That is the dominant cause of subagent resource-exhaustion during plan / document generation, and the source of long runtimes. This section replaces that. Code-producing / refining agents (`software-engineer`, `code-optimizer`) already write to files and are out of scope here — including when those roles run via Claude offload (`backend: claude`); the transport `claude-code` does not author artefacts itself.

## Authoring protocol (every document-producing subagent)

0. **Decompose into a TodoWrite authoring list before writing any section.** The first action of any document-producing run is to build a `TodoWrite` list with **one todo per required section / segment** of the artefact's outline (for `staff-engineer` §6, one todo per module; for a wave-structured plan, one todo per wave-section). This list is the structural enforcement of incremental authoring — it makes "one section at a time" unavoidable instead of relying on the model's restraint. The agent then authors strictly one todo at a time: mark the todo `in_progress` → write **only that section** to the target file via an edit → mark it `completed` → move to the next. It does **not** write more than the current section, and never the whole document, in a single response/turn. This is what prevents the one-shot generation that causes resource-exhaustion / timeout.
1. **Persist to a file; do not emit the document in chat.** The subagent writes its artefact to a target file via file-edit tools. The file is the single source of truth for the artefact's content.
2. **Author incrementally, one todo at a time.** Build the document one section (or one wave) at a time with successive edits, driven by the §0 todo list. Never generate the entire document in a single response.
3. **Never re-emit prior sections.** On each turn — including every checkpoint return and every resume — the chat output is only a short delta summary of what was just written, the file path, and (at a checkpoint) the `cursor-checkpoint` marker. The subagent never re-prints the accreting document in chat; on resume it edits the file in place, it does not reproduce earlier sections.
4. **Bounded per-turn output.** Each turn writes one bounded segment (the current todo's section) and returns a short summary. This keeps both the subagent's output size and the parent's context small.

## Completeness contract (no partial handoff)

Incremental authoring is a delivery mechanism, not a content reduction. Completeness and detail are never traded away to save output.

1. **Status marker.** The artefact file carries an explicit status header — `status: in-progress` while it is being authored, flipped to `status: complete` only when it is finished.
2. **Definition of done.** A producer may declare its `produces` artefact done — and the parent may mark that artefact satisfied — **only** when (a) **every authoring todo from §0 is `completed`** (every required section of the agent's standard outline is written in the file), and (b) the agent's own quality-bar / self-check has passed against the full file. Both conditions are necessary; a half-finished todo list can never be marked complete.
3. **A checkpoint pause is not a completion.** A `cursor-checkpoint` return is a request for input mid-authoring; it never marks the artefact satisfied and never signals the artefact is ready to consume.
4. **No consumption of incomplete artefacts.** A downstream subagent must never read an `in-progress` artefact and fill the gaps by inference. If an artefact a consumer needs is missing required sections or is not marked `complete`, the consumer raises a single blocking question rather than guessing. The parent does not dispatch a consumer node until its upstream artefact is `complete`.

## Proportional depth, bounded below by the quality bar

Outline depth right-sizes to task scope — a small feature gets a shorter document than a new platform. But "proportional depth" governs scope only; it is never licence to drop a mandatory section, skip the traceability / checklist, or thin out required detail. The agent's mandatory outline and quality-bar floor hold regardless of task size.

## Transient vs deliverable + the per-task temp working dir

1. **The parent designates a per-task ephemeral working directory** in the system temp area, outside the repo (for example under `$TMPDIR/cursor-agent-work/<task-id>/`).
2. **Intermediate artefacts** — those consumed only by downstream subagents and not requested by the user as an end-goal — are written into that temp working dir. They are the task's shared working memory across resumes and across subagents.
3. **The terminal / deliverable artefact** — what the user actually asked to keep — is written into the repo at the intended path, never into the temp dir.
4. **The parent passes each subagent, at invocation, its target file path and a transient-vs-deliverable flag**, so the subagent writes to the right place without guessing.

## Cleanup (only after successful completion)

When the terminal artefact is produced and orchestration completes successfully, the parent **deletes the per-task temp working dir automatically, without a confirmation prompt**. This is a standing, pre-authorized policy, strictly scoped to that ephemeral temp working dir — it never deletes repo files and never deletes a deliverable. Cleanup fires only on successful completion: never mid-task, and never while any artefact is still `in-progress` or a consumer still needs to read it. This is the one carve-out to the destructive-delete clause of `~/.cursor/rules/ask-dont-assume.mdc`, and it is bounded by being temp-only and pre-authorized; any deletion outside the task's own temp working dir is still a checkpoint.

## Cross-references

- The dependency-graph procedure in `SKILL.md` §4 distinguishes the terminal artefact (deliverable) from intermediate producer outputs (transient). That distinction drives the repo-vs-temp placement above.
- `SKILL.md` §6: an artefact is marked satisfied only on a complete terminal return, never at a checkpoint pause.
- `SKILL.md` §10: the plan-time Orchestration workflow marks each artefact node as deliverable or transient so the placement and cleanup are visible up front.
