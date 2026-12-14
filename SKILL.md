---
name: herdr-loop
description: Execute requested Herdr plan loops from ready plans or one-off formatting, with a persistent leader and independent, single-task workers and reviewers. Skill creation never starts tasks.
---

User: Simplified Chinese. Agent messages: short English, goal/context/constraints/output. Follow repo rules and current authorization; historical plan approvals grant nothing. No automatic git add/commit/deploy/dependency installation.

Entry
- "$herdr-loop 按 <计划文件路径> 开始工作": Read the input at entry, before creating roles. Valid JSON with identifiable execution steps -> use original path and start/reuse leader with execution authorization. Skip formatter. Prose/Markdown/unorganized JSON -> fresh formatter for this plan only. Judge content over extension. See [plan routing](references/protocol.md#计划入口).
- Formatter proposes conversion before writing. After persisting and validating the plan, it asks whether to start now or keep only the file. Start now -> formatter starts a fresh session named leader, sends working rules and paths, confirms startup, then closes its own session and dedicated window. Keep only -> deliver path and close formatter. See [formatter handoff](references/protocol.md#formatter).
- "$herdr-loop 继续上次工作": Find project records: one clear unfinished run -> verify/resume; multiple -> ask. A fresh read-only recovery worker verifies prior artifacts. Reuse the run's living leader.

Boundaries/setup
- All Codex inside Herdr; first check HERDR_ENV=1; otherwise stop Herdr operations, explain.
- Read [protocol](references/protocol.md), only role-permitted materials; tools: [helper](references/helper.md). Send role entry/current paths, not full protocols/plans/history.
- Read the version-matched Herdr guidance with `herdr --skill`. Check `herdr --help` or the relevant subcommand help for syntax. Never probe a creation command with missing arguments.
- Routine messages between registered panes in the current run (dispatch, READY, START, Done, and BLOCKED) are pre-authorized. Send them with one direct `herdr agent prompt <pane-id> <message>` call using a verified pane ID and literal arguments. Check `HERDR_ENV` separately. Do not prepend PowerShell expressions, wrap the call in a script, or request per-message user approval. Authorization to send a message does not authorize changes beyond the current task scope.
- On Windows, run the Herdr server and Codex clients at compatible permission levels. Prefer starting a new Herdr session and its Codex clients as the same non-elevated user. If a literal prompt returns the elevated-server `PermissionDenied` error, check the Codex command-prefix rule and the Herdr server/client privilege levels. Treat a confirmed mismatch as a transport blocker, report it once, and schedule repair of the launch setup. Do not retry routine messages with `require_escalated`.
- If an elevated Herdr server must accept non-elevated clients, `--allow-unelevated-clients` is an explicit server startup choice for an approved maintenance window. Validate delivery with a temporary pane before using a new setup. Never restart the server while it hosts a living leader.
- On Windows, create a sibling pane with `herdr pane split --current --direction right --no-focus` (or `down`, according to pane layout) when the source pane is in the project directory and `terminal.new_cwd` is `follow` (the default). Otherwise pass the resolved absolute project path as a quoted literal with `--cwd`.
- Create roles in the current workspace/project cwd. Take IDs from creation responses and start fresh Codex sessions without resume/old session. Formatter has a dedicated window or tab safe to close. Create leader outside it.
- New run: .herdr-loop/<run-id>/. Name the new leader session and pane leader. Preserve every leader for the lifetime of the workspace, including after completion, blockage, interruption or recovery. Never close, stop, kill, restart or replace a living leader, directly or via its pane, tab, window or workspace. Protect IDs, including when cleaning up children.
- Leader reads the plan, sends task IDs and necessary context, records dispatch state, and manages owned children. Its file access is limited to the plan and governing instructions. Use short messages for status and pass local report paths for handoffs. Never read business files, reports, diffs or validation logs, or do worker/reviewer work, including during FINAL_AUDIT.
- Formatter, worker and reviewer are disposable. Each new session handles one assigned task only. Close its session and pane after it delivers its result and stops writing. A fix, re-review, final audit or recovery gets a fresh session.
- Done means complete durable report and no further sender writes. Only independent valid PASS passes; provisional scheduling != PASS.

Loop
1. RUN_NEXT -> leader sends a specific plan step ID to a fresh worker. Worker verifies authorization and dependencies, renames and sends START before editing. Leader records START.
2. At START pre-register the single independent reviewer and arm the upload-failure handoff in [protocol](references/protocol.md#上传失败后的复核接管). For armed rounds use worker publish, leader release, reviewer wait and the same reviewer on recovery. For an unarmed legacy round, follow the existing dispatch below.

   Unarmed Worker Done: validate run/task/round/sender/required fields, record WORKER_DONE, confirm writes ended and close worker. Dispatch a fresh reviewer with the plan step, worker report path and round for independent review.
3. Reviewer Done: record REVIEW_DONE before close/dispatch. Close reviewer, then follow NEXT/FIX/DEFERRED/FINAL_AUDIT/BLOCKED. FIX -> fresh worker receives the same task ID and review report path, then checks and fixes the reported issues.
4. After normal queue ends, immediately tell user provisional items; resolve through same loop. Only after all items handled enter FINAL_AUDIT.
5. Missing messages/blocked/unknown/timeouts/exits != success. Check Herdr; optional fresh disposable read-only recovery worker verifies artifacts, sends instructions. Never close active agents without matching current-round valid Done; record abnormal agents ORPHAN; No concurrent old/new business writes.
6. Wait <=60s/segment with necessary progress; obey project validation timeouts; wait timeout != validation failure. Continue fixes until PASS or BLOCKED. Same issue, two consecutive rounds without progress -> BLOCKED, notify user; other ready tasks may proceed.

FINAL_AUDIT -> dispatch a fresh independent reviewer for the final audit only. Reviewer writes the audit locally and sends a short verdict and next action. Gaps -> same fresh-worker/reviewer loop. Leader reports the result and stays resident.
