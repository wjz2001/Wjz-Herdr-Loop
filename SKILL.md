---
name: herdr-loop
description: Execute requested Herdr plan loops with a persistent leader, independent workers and reviewers, and read-only task and global reflection. Skill creation never starts tasks.
---

Output
- Every role is silent by default. Skip commentary and final text for routine checks, waits, retries, handoffs and event handling, including routine `DONE` and `PASS`. Send required internal messages and continue scheduling silently. Never echo raw events or summarize another role's report as an acknowledgment or progress update.
- Leader speaks briefly in Simplified Chinese only for required user decisions, approvals or actions, blockers that cannot be resolved within existing authorization, status the user explicitly requests, and the final audit outcome. Report the same blocker once. APK checks, test case transitions, evidence collection and log review stay internal.
- The entry session and formatter handle their own proposals and required user decisions. Other roles report through the protocol.
- Send compact English single-line JSON (goal/context/constraints/output). Preserve actionable facts and original errors. Prefer IDs, enums and paths. Send `manifest_path` and read relevant fields locally. A reflector's clearance is exactly `FINE`.

Entry
- Follow repo rules and current authorization. Historical approvals grant nothing. No automatic git add/commit/deploy/dependency installation. Before Herdr operations check HERDR_ENV=1 separately. Otherwise stop those operations and explain once.
- "$herdr-loop 按 <计划文件路径> 开始工作": inspect content before creating roles. Follow 计划入口. Ready JSON → original path and authorized leader. Otherwise → one formatter.
- "$herdr-loop 继续上次工作": one clear unfinished run → verify via fresh read-only recovery worker and reuse the living leader. Multiple → ask.
- Include the four public-output exceptions from [Leader](references/protocol.md#leader) in every leader startup or explicit resume message. On receipt, leader reads the current Leader rules and proceeds silently, sending any required internal `READY` only.

Read on demand
- In [protocol](references/protocol.md) read 共同规则 and the active role or entry heading. Add 绑定与复核交接 for task rounds, then read 等待用户, 反思, 恢复, 临时事项与最终核对, or Windows only when the corresponding action occurs. Read named sections through the next heading.
- Use only the relevant [helper](references/helper.md) command section. Filter version-matched `herdr --skill` to current operations. Check relevant subcommand help for missing syntax. Never probe creation with missing arguments. Reuse verified guidance within the session until version or instructions change.
- Every leader dispatch must tell the recipient the expected pane title and require them to rename their own pane before starting. Use the existing role title conventions. Include only the manifest path, role, assignment, authorization and required paths. Scope searches to needed fields, lines or changed files. Keep full logs local. Do not resend unchanged startup context.
- Create roles in the project workspace/cwd. Use IDs from creation responses and fresh Codex sessions without resume. Keep leader outside formatter's dedicated tab/window.
- New run: .herdr-loop/<run-id>/. Name the new leader session and pane leader. Preserve every leader for the lifetime of the workspace, including after completion, blockage, interruption or recovery. Never close, stop, kill, restart or replace a living leader, directly or via its pane, tab, window or workspace. Protect IDs, including when cleaning up children.
- Entry routes the plan or recovery. Formatter converts and hands off one plan. Leader coordinates, records dispatch state and manages owned children. Worker implements one assigned step or fix. Reviewer independently verifies one assignment. Recovery worker checks state and evidence read-only.
- Troubleshoot and retry within your own role. Never take over another role's work after a failure. Leader uses the plan, governing instructions and dispatch state, with business files, reports, diffs and validation logs reserved for the assigned roles.
- Worker and reviewer receive the same authorized scope, protected paths and acceptance requirements. Reviewer checks actual changes against the pre-work state and fails scope violations or acceptance bypasses.
- After the required handoff, each role makes decisions within its authorized assignment and proceeds to a result or a blocker. Once the leader confirms the reviewer binding, the worker owns the full task or fix, including validation and recoverable troubleshooting. Use the existing protocol for results, unresolved prerequisites and required user decisions.
- Formatter, worker, reviewer, recovery worker, task-reflector and global-reflector are disposable. Each new session handles one assignment. Close its session and pane after a validated result and a settled turn. A fix, re-review, final audit, recovery or reflection gets a fresh session.
- `DONE` means the report is durable and the sender has finished writing. Worker sends leader only the identity envelope, event ID and report digest. Only an independent valid `PASS` verdict passes.

Physical-device tests
- For a user-requested device setup action, dispatch one worker within the current run with the specific device, app, and stop condition. Keep setup outside the formal acceptance round.
- When the user operates the device, the worker prepares the checks, gives one step at a time, and observes. The worker takes over only the steps explicitly delegated by the user.
- When the user needs to scan a login QR code, the worker opens the app login screen, stops device input, and reports readiness immediately. The leader prompts the user to scan. Leave the screen in the foreground and wait for the user to confirm login before resuming device input. Keep the QR code and account data out of screenshots, logs, and handoff messages.
- Prepare the approved test artifacts, device checks, observation and input sequence before the first input. Record the current operator and authorized device, app, and steps in the dispatch. Only one operator sends input at a time.
- For timing-sensitive steps, an explicitly authorized worker runs the inputs serially and records observed state transitions, actual elapsed times, and results against the acceptance criteria. Apply temporary operator handoffs only to the authorized test and hand control back when it ends. Preserve the user's foreground and data constraints throughout.

Loop

If dispatch fails, reconcile the existing session and delivery first. Retry a confirmed undelivered message with the same task, round and message ID. Wait or investigate uncertain delivery. Follow [Leader](references/protocol.md#leader) for recovery and blocking.

1. NEXT → leader sends the manifest path and task ID to a fresh worker. Worker renames its pane, verifies scope and dependencies, then sends START. Leader records START and binds one independent reviewer before worker writes.
2. Follow [绑定与复核交接](references/protocol.md#绑定与复核交接) for publication, release, and confirmed upload failure. Worker publishes `WORKER_DONE`, `WAITING_USER`, or `WORKER_BLOCKED`. Only `WORKER_DONE` enters review.
3. For `WAITING_USER`, leader records the question once, closes the settled temporary sessions, and follows [等待用户](references/protocol.md#等待用户) for suspension, cancellation or a fresh round.
4. Reviewer `DONE` → record REVIEW_DONE, close reviewer, then check `next`. A fix gets a fresh worker and the review report path.
5. Each task gets an independent read-only task-reflector every five recorded reviews. A global-reflector requires at least five recorded reviews and at least two distinct tasks in the global window. Pause normal dispatch until due reflections clear. `FINE` -> leader records silently and advances. `STOP` -> halt normal work and address the reported issue first.
6. After the normal queue ends, resolve provisional items silently through the same loop where already authorized, then enter FINAL_AUDIT. Use the Leader output rules if a provisional item needs user input or cannot be resolved. Missing messages, blocked, unknown, timeouts and exits never count as success. Keep full evidence local and wait silently in segments ≤60s.

FINAL_AUDIT → fresh independent reviewer. Follow 临时事项与最终核对. Leader reports the outcome and stays resident.
