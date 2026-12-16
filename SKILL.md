---
name: herdr-loop
description: Execute requested Herdr plan loops from ready plans or one-off formatting, with a persistent leader and independent, single-task workers and reviewers. Skill creation never starts tasks.
---

Output
- Routine work is silent in every pane, in every language. Skip intentions, setup/skill recaps, checks, registration, binding, waits, retries, routine validation and handoff narration. Never echo events, JSON or status placeholders to the user.
- The entry session (then leader) speaks once per material change in concise Simplified Chinese: required decisions/approvals, blockers, changed scope or risk, deferred items, requested status and final results with gaps. Formatter handles its own proposal and choice. If a higher rule requires an update, combine obligations in the shortest useful message.
- Between agents use compact single-line JSON (goal/context/constraints/output), IDs, enums and paths. No prose summaries. After sending Done, end the turn without a second summary.

Entry
- Follow repo rules and current authorization. Historical approvals grant nothing. No automatic git add/commit/deploy/dependency installation. Before Herdr operations check HERDR_ENV=1 separately. Otherwise stop those operations and explain once.
- "$herdr-loop 按 <计划文件路径> 开始工作": inspect content before creating roles. Follow 计划入口. Ready JSON → original path and authorized leader. Otherwise → one formatter.
- "$herdr-loop 继续上次工作": one clear unfinished run → verify via fresh read-only recovery worker and reuse the living leader. Multiple → ask.

Read on demand
- In [protocol](references/protocol.md) read 共同规则 plus only the active role or entry heading. Add 上传失败后的复核接管 for task rounds, 恢复 for recovery, 临时事项与最终核对 for deferred work/audit, Windows for Windows setup or transport errors. Select named sections through the next heading, e.g. `rg -U '^## (共同规则|Worker|上传失败后的复核接管)\r?\n([^#\n][^\n]*\n|\n)*' references/protocol.md` for a worker.
- Use only the relevant [helper](references/helper.md) command section. Filter version-matched `herdr --skill` to current operations. Check relevant subcommand help for missing syntax. Never probe creation with missing arguments. Reuse verified guidance within the session until version or instructions change.
- Dispatch role, task, authorization and required paths only. Scope searches to needed fields, lines or changed files. Keep full logs local. Return exit codes, paths and relevant failures to the model. Expand when evidence requires it.
- Create roles in the project workspace/cwd. Use IDs from creation responses and fresh Codex sessions without resume. Keep leader outside formatter's dedicated tab/window.
- New run: .herdr-loop/<run-id>/. Name the new leader session and pane leader. Preserve every leader for the lifetime of the workspace, including after completion, blockage, interruption or recovery. Never close, stop, kill, restart or replace a living leader, directly or via its pane, tab, window or workspace. Protect IDs, including when cleaning up children.
- Leader accesses only plan and governing instructions, maintains dispatch state and manages owned children. Never read business files, reports, diffs or validation logs or perform worker/reviewer work, even during FINAL_AUDIT.
- Formatter, worker and reviewer are disposable. Each new session handles one assigned task only. Close its session and pane after it delivers its result and stops writing. A fix, re-review, final audit or recovery gets a fresh session.
- Done means complete durable report and no further sender writes. Only independent valid PASS passes; provisional scheduling != PASS.

Loop
1. RUN_NEXT -> leader sends a specific plan step ID to a fresh worker. Worker verifies authorization and dependencies, renames and sends START before editing. Leader records START.
2. At START pre-register one independent reviewer. Follow [binding and recovery](references/protocol.md#上传失败后的复核接管) for arm → publish → release/wait. Reuse that binding on recovery.

   Unarmed Worker Done: validate run/task/round/sender/required fields, record WORKER_DONE, confirm writes ended and close worker. Dispatch a fresh reviewer with the plan step, worker report path and round for independent review.
3. Reviewer Done: record REVIEW_DONE before close/dispatch. Close reviewer, then follow NEXT/FIX/DEFERRED/FINAL_AUDIT/BLOCKED. FIX -> fresh worker receives the same task ID and review report path, then checks and fixes the reported issues.
4. After normal queue ends, immediately tell user provisional items; resolve through same loop. Only after all items handled enter FINAL_AUDIT.
5. Missing messages/blocked/unknown/timeouts/exits != success. Check Herdr; optional fresh disposable read-only recovery worker verifies artifacts, sends instructions. Never close active agents without matching current-round valid Done; record abnormal agents ORPHAN; No concurrent old/new business writes.
6. Wait silently in segments ≤60s. Resume the same wait on timeout. Preserve project validation timeouts. Continue until PASS or BLOCKED. Same issue, two consecutive rounds without progress → BLOCKED, notify once. Other ready tasks may proceed.

FINAL_AUDIT → fresh independent reviewer. Follow 临时事项与最终核对. Leader reports the outcome and stays resident.
