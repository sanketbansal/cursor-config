# Claude offload brief contract

Canonical brief template for role-backed Claude Code offloads. The Cursor parent (or the thin `claude-code` transport) writes this to a temp file and passes the path to `claude-code.runner.sh run`. Never put the brief on the shell argv. Never paste the role prompt body into Cursor context — pass `role=<id>` so the runner loads `agents/<role>.md` via `--system-prompt-file`.

Load this file when assembling an offload brief. Sibling: [SKILL.md](SKILL.md) §4.5 Backend selection.

## Required sections (in order)

Use these markdown headings exactly so briefs stay parseable by humans and relays:

```markdown
# Claude offload brief

## 1. Role
- role_id: <agent-id>
- role_prompt_path: <absolute path the runner will resolve; informational only — do not paste body>
- backend: claude

## 2. Parent instructions / wave
<verbatim parent instructions>
- wave_id: <optional>
- todo_id: <optional>

## 3. Input artefacts
- <artefact-type>: <absolute or cwd-relative path>
(list every consumed artefact path; state "none" if empty)

## 4. Pre-fetched external context (MCP)
<prose findings with citations — ticket keys, doc URLs, mock frames, dashboard panels>
(state "none" when nothing was fetched)
Claude cannot reach Cursor MCP; anything omitted here is invisible.

## 5. Success criteria
- <bullet list of done-when signals>

## 6. Constraints
- do_not_touch: <paths or "none">
- permission_mode_hint: plan | acceptEdits | bypassPermissions
- style / standards paths the role must honour

## 7. Gate commands
- <exact lint / typecheck / test commands, or "none">
These are for the **role** to run inside Claude; the runner does not invent or execute them.

## 8. Checkpoint contract
Emit a fenced `cursor-checkpoint` block exactly as your role prompt requires.
Set `agent:` to your **role id** (e.g. `staff-engineer`), never `claude-code`.
On terminal success, emit **no** checkpoint fence.

## 9. Resume (omit on first call)
- session_id: <uuid from prior envelope>
- user_answer: |
    <verbatim user answer from AskQuestion>
- continue_instruction: Apply the answer. Advance to the next checkpoint or terminate with the role's deliverable.
```

## Assembly rules

1. Parent discovers `role` from the artefact graph; backend selection is orthogonal (SKILL.md §4.5).
2. Parent or transport runs external-context discovery for read-only MCP and inlines section 4.
3. Write-class MCP stays on Cursor after a relayed checkpoint — never ask Claude to call Cursor MCP.
4. On checkpoint resume: same `role`, same `session_id`, set `CLAUDE_CODE_RUNNER_RESUME=1`, fill section 9 only; do not rebuild sections 1–7 unless the user changed scope.
5. After `available: true` with no checkpoint, the parent marks the **role's** `produces` satisfied — not `claude-code`'s.
