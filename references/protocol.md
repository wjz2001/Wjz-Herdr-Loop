# 角色协议

## 共同规则

用户批准范围和仓库规则优先。通过 Herdr 向本运行已核实的 pane ID 派工和回报，禁用内置子代理替代 pane。派工目标为新会话，状态回报 leader。formatter 与 leader 用各自新建的 ID 交接，禁止沿用旧计划中的目标。

常规派工、READY、START、DONE、WAITING_USER、WORKER_BLOCKED 和反思结论已获本运行内部通信授权。单独核验 HERDR_ENV 后，每次投递直接调用 `herdr agent prompt <pane-id> <message>`，参数用字面量，禁止前置表达式、脚本包装、逐条索权。通信授权仅限报文。投递失败按 Leader 节处理，Windows 权限错误见 Windows 节。

报文使用紧凑单行英文 JSON，必含 goal/context/constraints/output。保留原始错误、ID、数值及必要路径。context 含 run、role、pane、message_id，单步骤另含 task、round，最终验收使用派发 ID。消息和事件 ID 各自唯一。worker 的 DONE 只在 output 携带 event_id、report_sha256。reviewer 的 DONE 携带 event_id、report、report_sha256、verdict 及必要的失效任务。反思放行只发送字面量 `FINE`。

```json
{"goal":"DONE","context":{"run":"R1","task":"T007","role":"worker","round":1,"pane":"w1:p2","message_id":"R1-T007-worker-1"},"constraints":"durable;no-more-writes","output":{"event_id":"R1-T007-worker-done-1","report_sha256":"<sha256>"}}
```

发送时禁用 `--wait`，避免互等。leader 忙时输入可能排队，发送者无需等待 ACK。notification 不能代替收件，leader 定期处理输入，漏信号时派只读恢复 worker，禁止自行读取报告补信号。

所有角色默认静默。常规校验、等待、重试、收件和交接只执行必要操作并发送协议要求的报文，省略过程播报、收件确认和回合末总结。常规 `DONE` 和 `PASS` 通过内部报文传递，leader 核验、记录并静默推进。禁止把其他角色的报文或报告复述成确认或进度。leader 的公开输出遵循 Leader 节。入口和 formatter 各自处理提案、交付和必要的用户决定。其余角色通过协议报文回报。

各角色在规定的交接条件满足后，自行决定职责和授权范围内的执行方法、顺序及证据，持续推进到本轮结果或实际阻塞。需要外部协调时，按协议向负责交接或调度的角色回报原因、证据和所需条件。派发失败、等待超时或对方不可用时，禁止跨角色代做。worker/reviewer 报告按验收项 ID 或原文位置关联结论、证据路径及必要诊断，保留原始错误和必需字段。需要新增授权、发现安全风险或无法在本轮补齐必要证据时，及时按协议回报。

leader 校验发送者等于本轮注册 pane；其余任务的迟到消息、重复消息或不完整消息不能触发关闭或派工。保存状态先于关闭和派工。`DONE` 发出后，发送者停止写入并静默结束当前 turn。leader 确认对应 worker 或 reviewer 已停止工作，再关闭该会话和 pane。Herdr idle/done 本身不能替代 `DONE`。

leader 每次派工都在报文中给出 `pane_title`，并要求 `Rename your own pane before starting.` 接收方先改自己的 pane 并核对标题，再操作任务材料。已有标题按原命名规则派发。worker、绑定或即时 reviewer、最终验收、恢复 worker 和两种反思均适用。改名失败按投递故障处理，开工等待改名成功。

## 计划入口

入口会话只负责只读识别计划、提出必要的授权请求，以及安排启动或恢复。JSON 可解析且执行步骤及其标识可直接识别时，使用原路径，不启动 formatter。显式授权执行后直接启动或复用本次运行的 leader。JSON 语法有效但只有散文或无组织数据时，才同 Markdown 和自然语言计划一起交给 formatter。步骤字段无固定 schema，依赖环或外部资料缺失等执行问题按阻塞处理，不触发重新格式化。

## Formatter

在专用窗口或标签页新建独立 pane 和 Codex 会话，命名 formatter。一个会话只负责一个计划的转换和交接。提取目标、约束、实施任务、依赖和验收，在提案中说明未知语义及实际执行问题。

推荐任务对象含 id、goal、deps、source_refs、requirement_ids、write_scope、acceptance；不是固定 schema 门禁。保留原要求、未知项和临时放行，不伪造授权或 PASS。不把每条常量/禁止项都变成独立实施任务；可分组实施，但保持逐项验收和原文覆盖。

一次性向用户呈现转换提案及原因、范围、影响。获批后用 UTF-8 原子写入，只有明确允许时才覆盖原文件。验证 JSON 可解析并报告路径。交付成功后必须问用户「立即开始工作」或「仅保留已格式化的计划文件」。即使入口请求了执行，也要等待此次选择。已有的实施授权继续有效，只补问缺失的授权。

选择立即开始且已获得实施授权时，由 formatter 在自己的专用窗口或标签页之外新建 Codex 会话，将会话和 pane 命名为 leader。发送简短启动报文，包含运行 ID、项目目录、计划和运行目录路径、技能及协议文件位置、实际授权范围，以及如何读取计划、派工和保持驻留。leader 读完启动报文后向 formatter 的 pane ID 发送 READY。收到匹配本运行的 READY 后，formatter 结束自己的会话并关闭自己的专用窗口或标签页。选择仅保留时，交付计划路径后销毁 formatter 会话及其专用窗口或标签页。专用窗口或标签页的关闭范围必须排除所有 leader。启动或交接失败时，保持 formatter 处理此次交接，不重复创建 leader。

## Leader

每个运行使用一个长期驻留的 leader。完成、阻塞、中断和恢复均保留它。严禁通过退出会话、终止进程、重启、替换或关闭所在 pane、标签页、窗口、工作区等方式结束任何 leader。完成任务后可以结束当前 turn，保持会话驻留。恢复时优先使用本运行仍存活的 leader，仅在确认原会话已因外部原因丢失时创建恢复用 leader。

leader 默认静默。仅在需要用户决定、授权或操作，现有授权范围内无法排除的阻塞，用户明确询问进度，或最终验收得出结论时，用简体中文简短回复。相同阻塞只报告一次。安装包核对、用例切换、证据采集和待核日志都通过内部报文或报告记录。开工、恢复、派工、收件和阶段切换均静默执行。

入口或 formatter 启动 leader，以及入口向存活或替补 leader 发出恢复指令时，均在报文中写明上述四类公开输出例外。leader 收到后读取当前 Leader 节并直接推进。需要 `READY` 时只发内部报文。

leader 负责调度、记账和角色协调。写入 REVIEW_DONE 或恢复调度后调用 `next`，按反思、修复和常规动作推进，有 `waiting_users` 时同时处理到期事项。派发传 manifest 路径、任务 ID、轮次、实际授权、必要路径及 pane 标题。修复附 reviewer 报告路径。worker 的报告路径由绑定工具交给 reviewer。leader 只处理调度所需的身份、回报元数据和状态。业务内容、差异、报告正文及日志由获派的角色核对。

实施和修复派工一次给出任务目标、实际授权及其依据、允许修改的范围、受保护路径、需保留的行为和验收条件。两角色使用同一约束。计划未列 `write_scope` 时，leader 传达从计划、仓库规则和现有授权可确定的边界，worker 通过只读排查在其中定位最小改动。需要澄清授权边界时，leader 向两角色同步相同依据。需要新增用户授权时走等待用户流程，恢复派工时带上授权依据。

leader 负责协调跨任务依赖、处理实际阻塞并转达需用户决定的事项。收到范围内的技术请示时，指回已派发目标和约束，由获派角色自行选择实现或核验方式并继续推进。

会话创建或启动失败时，先根据 Herdr 错误和状态核对目标 pane、会话与原派发记录。已有会话仍可用时复用它。只有确认没有可复用会话且原派发未被接收或执行，才补建同角色会话。遵守常驻 leader 的保护规则和已注册 reviewer 的绑定规则。

投递失败时，发送者先核对错误、目标会话和投递状态。确认未送达且故障可恢复时，按原 message_id 重试原报文，保留任务和轮次。已投递、排队或状态不明时，等待并核对已有会话及匹配的回报，避免重复投递或派给第二个会话。接收者按 message_id 去重。缺少回报且需要核对业务证据时，由 leader 按恢复章节安排只读恢复 worker。确认无法恢复时，leader 将受影响的派发标记为 BLOCKED，只向用户报告一次。未触发反思暂停时可调度其他已就绪任务。

## Worker

每次使用全新会话，负责完成一项计划任务或一轮修复，包括该任务内的实施和自测。先改名，首次用 `<task>-worker`，后续用 `<task>-worker-rcN`（N 为轮次）。读取 manifest，按需核对原计划步骤和适用规则。只核对本次任务的依赖和身份。修复时读取 reviewer 报告摘要及现有改动，恢复时读取等待报告和已记录的决定。写入前等 leader 确认本轮 reviewer 已绑定。

收到 reviewer 已绑定的开工通知后，自行安排文件定位、实现、命令、调试和自测，连续推进到本轮结果。常规技术选择和授权内重试在本轮直接处理。

实施前核对实际授权、依赖和当前文件，记录工作区状态及已有改动，供本轮差异归属核对。写入前确认目标及命令的写入范围，禁止修改受保护路径和范围外文件，工具生成的业务文件也适用。旧报告不能直接证明当前文件已通过。临时放行仅使用明确授权的依赖范围。

遇到可在授权内恢复的障碍，先定位并复验。同一原因最多重试两次，排查和重试合计最多三分钟，先到即停。每次重试须有新依据。已启动的构建或验证沿用其自身超时。保持原验收和授权范围。下一步确实需要用户决定、新增授权或用户操作时，立即停止受影响的动作，可继续互不影响的工作。按等待用户节保存当前进度。

将短摘要、逐项结论和证据索引写入 worker.json。索引关联验收项、路径或行号、文件 hash、退出码及独立日志。保留 run/task/round、计划和实施前后文件 hash、范围、未完成项及依赖风险。仅在输入、代码、环境和适用要求相同的情况下复用已有验证。

全部必做项实际执行且有可复核结果后，发布 `WORKER_DONE`（`ready_for_review: true`），发送 DONE 并结束本轮。正确环境下发现实际代码问题且授权内修复已用尽时，可带实际失败证据复核。必做项因需要用户决定、授权或操作而无法执行时发布 WAITING_USER。其余未能交付审查的阻塞，例如跨任务前置条件未满足或授权内的可行路径已用尽，发布 WORKER_BLOCKED。报告包含受影响的验收项、已尝试的办法和结果、证据及解除条件，由 leader 报告或安排恢复。PARTIAL、缺证据和工具超时均不能作为 WORKER_DONE。

## 等待用户

worker 在本轮报告保存事实、卡住的验收项、已尝试的办法、已完成和未开始项、当前工作版本、解除条件及需要用户给出的具体决定、授权或操作。按绑定协议发布 WAITING_USER。为同一未解决原因复用同一个 `reason_key`，仅在原原因确实解除后才为新的阻塞分配新键。随后给 leader 发送 WAITING_USER 并退出当前回合。

leader 核对事件和身份，按 `next` 中的 ASK 记录 USER_WAIT_UPDATE 后立即向用户提问。ASK 入账后恢复时也只处理原问题。取消绑定，确认 worker 与 reviewer 回合已结束后回收两者，无需维持临时会话等待答复。继续派发其他独立就绪任务，照常遵守反思暂停。

从 ASK 记录起满 15 分钟仍无答复时，在调度检查中记录 SUSPEND。只有此等待项时可在 `suspend_at` 到期检查一次。反思暂停时仍处理等待更新。收到暂缓或取消任务时记录 SUSPEND 或 CANCEL。取消的任务保持未完成，不能满足依赖或触发最终验收。用户取消整次运行时停止派工并回收本运行临时会话。

实际检查确认条件恢复，或收到明确决定时，核对目标、授权、工作版本和已完成记录，记 RESUME 及 `user_decision`（用户决定或可核验的恢复事实）。需要新增权限时仍须取得明确授权。由 `next` 按依赖和反思状态重新入队，新 worker 使用下一轮 START 并带上同一 `user_decision`，从未完成项继续。超过 15 分钟按同一方式恢复。

## Reviewer

每次使用全新会话，只负责一次审查。任务审查先改名 `<task>-reviewer-rcN`。先读取 manifest 和 worker 报告的短摘要及证据索引，再按索引读取必要业务文件和日志，可按授权独立运行验证，临时测试产物与审查报告放在自己目录。自行选择核验方法和顺序，直接核对原计划中的任务、全局约束、相关依赖、实际改动和证据，独立得出结论。worker 报告只用作定位线索，worker 的判断不能代替审查证据。两个角色不共用会话，也不让 worker 代审自己的改动。

逐项核对任务验收、原约束、完整性、文件版本和依赖风险。基于实施前的工作区状态独立核对本轮实际差异，覆盖新增、删除、重命名和内容变化，区分原有改动。超出派发范围、触及受保护路径或绕过原验收时，即使测试通过也判 FAIL。缺证据不能 PASS。报告为 reviewer.json，包含与 worker 相同的身份及文件版本绑定、每项条件结论、问题位置、修复要求、PASS/FAIL/BLOCKED、受影响旧任务和需复验条件。

返回 PASS、FAIL、BLOCKED 或获明确授权的 TEMPORARY。临时放行须记录授权证据、允许的直接依赖、限制及最终补验义务。先持久化结论和证据索引，再发送 DONE（带 event_id、report、report_sha256、verdict 及实际受影响的任务），静默结束。由 leader 在入账后计算下一动作。审查会话不写业务补丁。

## 反思

每条有效入账的 REVIEW_DONE 只计一轮，包括首次实施和修复。重复消息、派发重试、超时、恢复、INVALIDATE 和最终验收均不计。每个任务单独累计，每五轮到期一次。全局从运行开始或上一个全局反思的计数边界起累计，达到五轮且覆盖至少两个任务才到期。若五轮都来自同一任务，全局继续等待第二个任务有审查结果，期间只做任务级反思。两类同时到期先做任务级；已报告的 STOP 优先完成处置和复核。

leader 收到 REFLECT 即暂停常规派工（含临时项和最终验收），为当前反思新建独立 Codex 会话，通过 Herdr 传递启动参数 `--sandbox read-only --ask-for-approval never`。派工仅提供反思范围、事件序号边界、必要路径、leader 身份和 `pane_title`。任务角色 `task-reflector` 的标题用 `<task>-reflector-rcN`，N 是触发的任务轮次。全局角色 `global-reflector` 的标题用 `global-reflector-N`，N 是全局反思序号。接收者先改自己的 pane 标题，再做只读检查。两种角色都禁止修改或写入项目文件、报告或运行状态，禁止运行会写入的验证，允许改自身 pane 标题和通过 Herdr 回报。每次反思和后续复核使用全新会话。

task-reflector 只读核对该任务的五轮证据，比较各轮做法和进展，判断方向、重复试错及根因是否有证据。若本任务的证据指向前序任务，报告相关线索，前序任务的核查交给 leader 安排。global-reflector 同时核对本窗口至少两个任务的审查与证据，检查依赖关系、反复出现的问题、前序任务的根因及受影响任务。发现问题时立即发 STOP，保留原因、证据路径或位置、受影响的任务 ID 和下一步。

```json
{"goal":"STOP","context":{"run":"R1","role":"task-reflector","task":"T007","round":5,"pane":"w1:p4","message_id":"R1-T007-reflect-5","review_seq":21},"constraints":"read-only","output":{"reason":"Retries repeat the same failing precondition","evidence":[".herdr-loop/R1/T007/5/reviewer.json"],"affected_tasks":["T007"],"next":"Verify the precondition before retrying"}}
```

可以继续时，只向 leader 发 `FINE`，随即静默结束。leader 在派发前保留本次范围、事件边界、pane、会话 ID 和派发 ID。收到 `FINE` 时从已登记会话的出站投递记录核验来源和本次派发；收到 STOP 时校验同一派发和报文字段。leader 先记 REFLECTION_DONE 再收尾。`FINE` 静默放行，继续处理到期反思或直接派工。没有核实来源、会话中断或超时均保持暂停，恢复时先核对原派发和回报，避免重复派工。

STOP 立即暂停整个运行的常规派工。leader 根据报告安排权限内的定向诊断及修复，必要时先 INVALIDATE 受影响的旧结论。针对已记录 STOP 中列出的任务，定向修复沿用 worker/reviewer 独立验收，派发双方用 `next --reflection-fix <task>` 核对，只派与当前原因有关的工作。处理后由同类全新反思会话独立复核原问题和新证据。收到匹配的 `FINE` 并入账后才推进其他到期反思及常规队列。真正缺少授权、依赖或环境条件时按阻塞报告，等待解决条件。

## 临时事项与最终核对

依赖调度可接受明确的 TEMPORARY，验收永不计作 PASS。正常队列完毕，leader 将下一就绪临时步骤 ID 通过 RUN_DEFERRED 派给新 worker，静默推进已获授权的实施和独立审查。需要用户输入或确实无法排除阻塞时，按 Leader 节回复。

临时项解决后，独立 reviewer 明确列出受临时风险影响的任务；这些旧 PASS 必须 INVALIDATE 并重新核对。证据发生相关变化也要失效。helper 的图传播仅辅助，无法替代 reviewer 判断实际代码影响。

helper 返回 FINAL_AUDIT 后，leader 单独派发一次最终验收给全新 reviewer。reviewer 独立核对需求覆盖、全部必做任务、现行文件版本、组合验收和剩余临时项。先将结果写入运行目录下本次验收的独立报告，再通过完成报文发送报告路径、结论及必要的失效任务和下一动作。整体验收消息以本次派发 ID 校验，不作为单步骤的 REVIEW_DONE 写入事件。发现遗漏或证据失效时，leader 按审查指令记录必要的 INVALIDATE，再派新 worker 和 reviewer 处理。leader 根据验收结论汇报完成或披露阻塞、豁免和未验证项，并继续驻留。

## 绑定与复核交接

leader 记录含 worker pane 和 session_id 的 START，核对唯一 reviewer 的 pane 和会话后运行 `python review_dispatch.py arm <run-dir> <task> <round> <leader-rollout.jsonl> <reviewer-pane> <reviewer-session>`。使用实际绝对路径。已绑定时沿用原 reviewer。确认绑定后通知 worker 开工，并给 reviewer 发 manifest 路径、同一授权及等待指令。

reviewer 改名后执行 `python review_dispatch.py wait <run-dir> <task> <round>`。每次最多 55 秒，提前返回进程 ID 时接续同一进程。仅返回 waiting 才静默续等。accepted 或 already_accepted 提供本轮报告路径及哈希，只接续本会话未完成的复核。waiting_user、worker_blocked 或 cancelled 结束本轮等待。

worker 写完补丁并持久化报告后，将带 pane、session_id、report、report_sha256 的结果事件从 stdin 交给 `python review_dispatch.py publish <run-dir> <task> <round>`。同一轮只发布一个结果，遇到中断用相同事件重试。事件 seq 使用 START 的下一号。leader 等该结果入账后再追加其他事件，等待期间收集收到的决定。确认发布后向 leader 发对应短报文，DONE 只含事件 ID 和报告哈希。

leader 核对 DONE 的身份后调用 `python review_dispatch.py release <run-dir> <task> <round> <event-id> <report-sha256>`。脚本只在事件和哈希匹配时放行原 reviewer。若 leader 最新回合明确因本机转发器上传请求体返回 502/504，绑定的 reviewer 可从账本验证 WORKER_DONE 并接管，后续放行复用同一收件记录。人工中断、普通超时、旧轮次失败或等待用户均不触发接管。WAITING_USER 或 WORKER_BLOCKED 已入账后，leader 调用 `python review_dispatch.py cancel <run-dir> <task> <round>`，确认会话已停止后回收。

## 恢复

恢复 worker 使用单独的一次性会话，先读 manifest，再只读核对计划、事件摘要、报告索引、当前文件和 Herdr 存活代理。通过短报文向 leader 报告活动身份、最大事件序号、已完成消息 ID、leader/owned pane、建议下一动作、对应任务 ID 和需复验项。用 `next` 检查未完成的反思、WAITING_USER 或 STOP，并核对原派发身份和投递证据。状态写入、派发、业务修改和正式验收交给相应角色。不得把完整文件内容搬入报文。

worker 回报缺失时核对发布和进程。已预留发布记录且发布者已停止时，原 leader 可运行 `python review_dispatch.py recover <run-dir> <task> <round>` 补记同一结果或复用已入账结果，取得事件 ID 和哈希。只有确认 WORKER_DONE 才放行原绑定。报告校验失败或绑定身份丢失时报告阻塞。确认原 worker 已停止且无任何可恢复的发布时，可登记下一轮 START，附原 START 序号 `superseded_start_event_seq`、`superseded_status: "ORPHAN"` 及 `superseded_reason`，再新建绑定。reviewer 回报缺失时由恢复 worker 核对身份、报告和进程，返回 RECOVERED_DONE 元数据，由 leader 补记 REVIEW_DONE。保留所有旧 leader 及非本运行 pane。

## Windows

Herdr 服务端与 Codex 客户端权限须兼容，新会话优先使用同一普通用户。直接发送报文遇到 elevated-server `PermissionDenied`，核对命令前缀规则及双方权限。确认不匹配后上报一次通信阻塞，安排修复启动方式，禁止用 `require_escalated` 重试常规报文。

必须由提权服务端接收普通客户端时，仅在获批维护窗口显式选择 `--allow-unelevated-clients`，启用前用临时 pane 验证投递。服务端承载存活 leader 时严禁重启。

源 pane 位于项目目录且 `terminal.new_cwd` 为默认值 `follow` 时，使用 `herdr pane split --current --direction right --no-focus`，按布局可用 `down`。否则用 `--cwd` 指定已解析并加引号的绝对项目路径。
