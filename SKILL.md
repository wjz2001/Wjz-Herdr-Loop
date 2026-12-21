---
name: herdr-loop
description: Execute requested Herdr plan loops with a persistent leader, independent workers and reviewers, and read-only task and global reflection. Skill creation never starts tasks.
---

Output
- Every role is silent by default. Skip commentary and final text for routine checks, waits, retries, handoffs and event handling, including routine `DONE` and `PASS`. Send required internal messages and continue scheduling silently. Never echo raw events or summarize another role's report as an acknowledgment or progress update.
- The entry session, then leader, speaks briefly in Simplified Chinese for required decisions or approvals, material changes, blockers, deferred items, requested status and final results with gaps. Formatter handles its own proposal, delivery and choice. Other roles report through the protocol. If a higher rule requires an update, combine obligations in the shortest useful message.
- Between agents use compact English single-line JSON (goal/context/constraints/output). Preserve actionable facts and original errors. Prefer IDs, enums and paths. A reflector's clearance is exactly `FINE`. End the turn silently after a result.

Entry
- Follow repo rules and current authorization. Historical approvals grant nothing. No automatic git add/commit/deploy/dependency installation. Before Herdr operations check HERDR_ENV=1 separately. Otherwise stop those operations and explain once.
- "$herdr-loop 按 <计划文件路径> 开始工作": inspect content before creating roles. Follow 计划入口. Ready JSON → original path and authorized leader. Otherwise → one formatter.
- "$herdr-loop 继续上次工作": one clear unfinished run → verify via fresh read-only recovery worker and reuse the living leader. Multiple → ask.

Read on demand
- In [protocol](references/protocol.md) read 共同规则 plus only the active role or entry heading. Add 反思 for the leader and reflectors, 上传失败后的复核接管 for task rounds, 恢复 for recovery, 临时事项与最终核对 for deferred work/audit, Windows for Windows setup or transport errors. Select named sections through the next heading, e.g. `rg -U '^## (共同规则|Worker|上传失败后的复核接管)\r?\n([^#\n][^\n]*\n|\n)*' references/protocol.md` for a worker.
- Use only the relevant [helper](references/helper.md) command section. Filter version-matched `herdr --skill` to current operations. Check relevant subcommand help for missing syntax. Never probe creation with missing arguments. Reuse verified guidance within the session until version or instructions change.
- Every leader dispatch must tell the recipient the expected pane title and require them to rename their own pane before starting. Use the existing role title conventions. Include only the role, assignment, authorization and required paths. Scope searches to needed fields, lines or changed files. Keep full logs local.
- Create roles in the project workspace/cwd. Use IDs from creation responses and fresh Codex sessions without resume. Keep leader outside formatter's dedicated tab/window.
- New run: .herdr-loop/<run-id>/. Name the new leader session and pane leader. Preserve every leader for the lifetime of the workspace, including after completion, blockage, interruption or recovery. Never close, stop, kill, restart or replace a living leader, directly or via its pane, tab, window or workspace. Protect IDs, including when cleaning up children.
- Entry routes the plan or recovery. Formatter converts and hands off one plan. Leader coordinates, records dispatch state and manages owned children. Worker implements one assigned step or fix. Reviewer independently verifies one assignment. Recovery worker checks state and evidence read-only.
- Troubleshoot and retry within your own role. Never take over another role's work after a failure. Leader uses the plan, governing instructions and dispatch state, with business files, reports, diffs and validation logs reserved for the assigned roles.
- For implementation and fixes, leader gives worker and reviewer the same write scope, protected paths, and behavior and acceptance requirements. Worker pursues the smallest authorized fix and viable alternatives in the same round. Report BLOCKED only when reasonable authorized paths are exhausted or a required permission or prerequisite is missing. Reviewer checks actual changes against the pre-work state and fails scope violations or acceptance bypasses.
- Formatter, worker, reviewer, recovery worker, task-reflector and global-reflector are disposable. Each new session handles one assignment. Close its session and pane after a validated result and a settled turn. A fix, re-review, final audit, recovery or reflection gets a fresh session.
- Completion messages use `goal: "DONE"` with the required identity, event and report fields. `DONE` means the report is durable and the sender has finished writing. Only an independent valid `PASS` verdict passes; provisional scheduling != PASS.

Physical-device tests
- For a user-requested device setup action, dispatch one worker within the current run with the specific device, app, and stop condition. Keep setup outside the formal acceptance round.
- When the user operates the device, the worker prepares the checks, gives one step at a time, and observes. The worker takes over only the steps explicitly delegated by the user.
- When the user needs to scan a login QR code, the worker opens the app login screen, stops device input, and reports readiness immediately. The leader prompts the user to scan. Leave the screen in the foreground and wait for the user to confirm login before resuming device input. Keep the QR code and account data out of screenshots, logs, and handoff messages.
- Prepare the approved test artifacts, device checks, observation and input sequence before the first input. Record the current operator and authorized device, app, and steps in the dispatch. Only one operator sends input at a time.
- For timing-sensitive steps, an explicitly authorized worker runs the inputs serially and records observed state transitions, actual elapsed times, and results against the acceptance criteria. Apply temporary operator handoffs only to the authorized test and hand control back when it ends. Preserve the user's foreground and data constraints throughout.

Loop

If dispatch fails, reconcile the existing session and delivery first. Retry a confirmed undelivered message with the same task, round and message ID. Wait or investigate uncertain delivery. Follow [Leader](references/protocol.md#leader) for recovery and blocking.

1. RUN_NEXT -> leader sends a specific plan step ID to a fresh worker. Worker renames its pane first, verifies authorization and dependencies, then sends START before editing. Leader records START.
2. At START pre-register one independent reviewer. Follow [binding and recovery](references/protocol.md#上传失败后的复核接管) for arm → publish → release/wait. Reuse that binding on recovery.

   Unarmed Worker `DONE`: validate run/task/round/sender/required fields, record WORKER_DONE, confirm writes ended and close worker. Dispatch a fresh reviewer with the plan step, worker report path and round for independent review.
3. Reviewer `DONE`: record REVIEW_DONE before close/dispatch. Close reviewer and check `next` for reflection before continuing. FIX -> fresh worker receives the same task ID and review report path, then checks and fixes the reported issues.
   - Each task gets an independent read-only task-reflector every five recorded reviews. A global-reflector requires at least five recorded reviews and at least two distinct tasks in the global window. Do task reflection first when both are due.
   - Pause normal dispatch until due reflections clear. `FINE` -> leader records silently and advances. `STOP` -> halt normal work and address the reported issue first. Follow [反思](references/protocol.md#反思).
4. After normal queue ends, immediately tell user provisional items; resolve through same loop. Only after all items handled enter FINAL_AUDIT.
5. Missing messages/blocked/unknown/timeouts/exits != success. Check Herdr; optional fresh disposable read-only recovery worker verifies artifacts, sends instructions. Never close active agents without matching current-round valid `DONE`; record abnormal agents ORPHAN; No concurrent old/new business writes.
6. Wait silently in segments ≤60s. Resume the same wait on timeout. Preserve project validation timeouts. Continue until PASS or a confirmed blocker. A task blocker permits other ready tasks when no reflection stop is active.

FINAL_AUDIT → fresh independent reviewer. Follow 临时事项与最终核对. Leader reports the outcome and stays resident.
