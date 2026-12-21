# 角色协议

## 共同规则

用户批准范围和仓库规则优先。通过 Herdr 向本运行已核实的 pane ID 派工和回报，禁用内置子代理替代 pane。派工目标为新会话，状态回报 leader。formatter 与 leader 用各自新建的 ID 交接，禁止沿用旧计划中的目标。

常规派工、READY、START、`DONE`、BLOCKED 和反思结论已获本运行内部通信授权。单独核验 HERDR_ENV 后，每次投递直接调用 `herdr agent prompt <pane-id> <message>`，参数用字面量，禁止前置表达式、脚本包装、逐条索权。通信授权仅限报文。投递失败按 Leader 节的投递规则处理，Windows 权限错误见 Windows 节。

报文使用紧凑单行英文 JSON，必含 goal/context/constraints/output。自然语言字段用英文，保留原始错误、ID、数值、路径和证据，省略重复背景。context 必含 run、role、pane、message_id，单步骤另含 task、round，最终验收使用派发 ID。完成报文的 goal 固定为 `DONE`，消息 ID 和事件 ID 必须唯一。完成报文携带 event、report 及必要的 verdict/action/next_task。通过结论使用 `verdict: "PASS"` 随审查完成报文发送。反思放行只发送字面量 `FINE`，按反思节核验。示例中的 ID 和路径按实际替换。

```json
{"goal":"DONE","context":{"run":"R1","task":"T007","role":"reviewer","round":1,"pane":"w1:p3","message_id":"R1-T007-review-1"},"constraints":"durable;no-more-writes","output":{"event":"REVIEW_DONE","report":".herdr-loop/R1/T007/1/reviewer.json","verdict":"PASS","action":"NEXT","next_task":"T008"}}
```

发送时禁用 `--wait`，避免互等。leader 忙时输入可能排队，发送者无需等待 ACK。notification 不能代替收件，leader 定期处理输入，漏信号时派只读恢复 worker，禁止自行读取报告补信号。

所有角色默认静默。常规校验、等待、重试、收件和交接只执行必要操作并发送协议要求的报文，省略过程播报、收件确认和回合末总结。常规 `DONE` 和 `PASS` 通过内部报文传递，leader 核验、记录并静默推进。禁止把其他角色的报文或报告复述成确认或进度。入口和 leader 仅在需要用户决策、出现实质变化或阻塞、用户追问或交付结果时简短说明。formatter 负责自己的提案、交付和选择。其余角色通过协议报文回报。相同阻塞只对用户报告一次。

各角色只在自身职责和授权内排查、重试。发现职责外的问题时，把原因和下一步所需信息报告给负责交接或调度的角色。派发失败、等待超时或对方不可用时，禁止跨角色代做。worker/reviewer 报告按验收项 ID 或原文位置关联结论、证据路径及必要诊断，保留原始错误和必需字段。授权、安全或证据缺口须及时上报。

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

只负责调度、事件记录、角色协调和结果汇报。首次读计划及适用规则，选择依赖就绪步骤。收到回报后静默校验和记录，写入 REVIEW_DONE 后及恢复调度时用 `next` 优先检查反思，再推进常规动作。派发任务 ID、轮次、授权范围、运行目录、必要文件路径及接收方应改成的 pane 标题。修复附 reviewer 报告路径，审查附 worker 报告路径。保留调度、身份、去重、序号、授权、阻塞和关闭保护所需状态。仅管理本运行临时 pane，可查看 Herdr 状态。业务文件、差异、报告正文、验证日志、实施和审查均交给相应独立角色。

实施和修复派工写明允许修改的业务文件或目录、受保护路径、必须保留的行为和验收条件，并向本轮 reviewer 提供同一约束。计划未列 `write_scope` 时，从步骤、仓库规则和现有授权确定最小范围。需要澄清时，worker 可先做只读排查。worker 请求扩大范围时，leader 核对原因、所需最小范围和已有授权，缺少授权时向用户索权。新增范围在写入前由 leader 明确确认，本轮 reviewer 同步收到更新及授权依据。

会话创建或启动失败时，先根据 Herdr 错误和状态核对目标 pane、会话与原派发记录。已有会话仍可用时复用它。只有确认没有可复用会话且原派发未被接收或执行，才补建同角色会话。遵守常驻 leader 的保护规则和已注册 reviewer 的绑定规则。

投递失败时，发送者先核对错误、目标会话和投递状态。确认未送达且故障可恢复时，按原 message_id 重试原报文，保留任务和轮次。已投递、排队或状态不明时，等待并核对已有会话及匹配的回报，避免重复投递或派给第二个会话。接收者按 message_id 去重。缺少回报且需要核对业务证据时，由 leader 按恢复章节安排只读恢复 worker。确认无法恢复时，leader 将受影响的派发标记为 BLOCKED，只向用户报告一次。未触发反思暂停时可调度其他已就绪任务。

## Worker

每次使用全新会话，只实施并自行验证 leader 指定的一个步骤或一轮修复。启动后先重命名 pane，首次用 `<task>-worker`，修复用 `<task>-worker-rcN`。首次 round=1，第一次修复 round=2，reviewer 对应同一 round。改名后按任务 ID 读取原计划步骤、适用的全局约束及必要材料。用 `runtime.py next` 核对依赖和事件，按需追查相关原始记录。修复时先读取本地 reviewer 报告和现有改动。独立审查和后续调度交给相应角色。

实施前核对实际授权、依赖和当前文件，记录工作区状态及已有改动，供本轮差异归属核对。写入前确认目标及命令的写入范围，禁止修改受保护路径和范围外文件，工具生成的业务文件也适用。旧报告不能直接证明当前文件已通过。临时放行仅使用明确授权的依赖范围。

遇到障碍时，在本轮先利用现有证据定位原因，修复可恢复问题并重跑受影响的验收。优先复用现有实现和工具，选择能满足原验收的最小局部改动。未经授权，禁止增加大段旁路逻辑、引入依赖、改公共接口、吞掉错误、跳过检查或放宽验收。需要越出范围时，向 leader 提交原因、所需最小范围和影响，获确认前只推进范围内可独立完成的部分。

只有合理的授权内路径已用尽，或缺少必需权限、依赖或资料且无法在本轮取得时，才报 BLOCKED。先完成不受影响的验收项，报告已尝试的方法及结果、仍卡住的验收项、证据和解除条件。仍有可行路径时，在同一会话继续实施和验证。

持久化 worker.json：run/task/round、计划 hash、来源要求、实施前工作区状态及证据路径、实施前后文件 hash、完整改动范围、逐项验收结果、运行命令/退出码/证据路径、未完成事项和依赖风险。未经允许不覆盖用户改动或撤销旧任务。重复验证只有输入、代码、环境及适用要求均相同才复用。

业务补丁和报告全部写完，发送 `DONE`，静默结束本轮。没有“等待审查”阶段。即使 PARTIAL/BLOCKED 也不重新使用此 worker。失败后的修复来自另一个新 worker。

## Reviewer

每次使用全新会话，只负责一次审查。任务审查先改名 `<task>-reviewer-rcN`。只读业务文件，可按授权独立运行验证，临时测试产物与审查报告放在自己目录。直接核对原计划中的任务、全局约束、相关依赖、实际改动和证据，独立得出结论。worker 报告只用作定位线索，worker 的判断不能代替审查证据。两个角色不共用会话，也不让 worker 代审自己的改动。

逐项核对任务验收、原约束、完整性、文件版本和依赖风险。基于实施前的工作区状态独立核对本轮实际差异，覆盖新增、删除、重命名和内容变化，区分原有改动。超出派发范围、触及受保护路径或绕过原验收时，即使测试通过也判 FAIL。缺证据不能 PASS。报告为 reviewer.json，包含与 worker 相同的身份及文件版本绑定、每项条件结论、问题位置、修复要求、PASS/FAIL/BLOCKED、受影响旧任务和需复验条件。

依据已读事件加上本轮拟议结论，确定下一调度指令。使用 helper next 时可以从 stdin 传入本轮结论进行预演；它不替 leader 更新状态。leader 记录同一结论后新 worker 必须重新核对任务选择，发现不一致则 BLOCKED，不能擅自切换已指定任务。

- PASS：下一就绪任务 NEXT。正常任务全完成但有临时项时，预演 `--deferred` 并在 DEFERRED 报文中给出临时项及下一就绪任务 ID。全部处理完返回 FINAL_AUDIT。
- FAIL：FIX，继续派发下一轮修复。`next` 返回 REFLECT 或 REFLECTION_BLOCKED 时先处理反思。
- BLOCKED：可提供其他就绪任务 NEXT，但被阻塞任务保持未完成。没有就绪任务则 BLOCKED。
- TEMPORARY：只能依据本次明确的用户授权；报告保存授权证据、允许依赖 ID、限制和最终补验义务。

先持久化报告，再发送带 verdict/action 的 `DONE`，静默结束本轮。不写业务补丁，不再参与下一轮。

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

依赖调度可接受明确的 TEMPORARY，验收永不计作 PASS。正常队列完毕，leader 立即向用户提示剩余临时项，并把下一就绪临时步骤 ID 通过 RUN_DEFERRED 派给新 worker。已获授权的解决工作直接继续实施和独立审查。无就绪步骤时报告阻塞。

临时项解决后，独立 reviewer 明确列出受临时风险影响的任务；这些旧 PASS 必须 INVALIDATE 并重新核对。证据发生相关变化也要失效。helper 的图传播仅辅助，无法替代 reviewer 判断实际代码影响。

helper 返回 FINAL_AUDIT 后，leader 单独派发一次最终验收给全新 reviewer。reviewer 独立核对需求覆盖、全部必做任务、现行文件版本、组合验收和剩余临时项。先将结果写入运行目录下本次验收的独立报告，再通过完成报文发送报告路径、结论及必要的失效任务和下一动作。整体验收消息以本次派发 ID 校验，不作为单步骤的 REVIEW_DONE 写入事件。发现遗漏或证据失效时，leader 按审查指令记录必要的 INVALIDATE，再派新 worker 和 reviewer 处理。leader 根据验收结论汇报完成或披露阻塞、豁免和未验证项，并继续驻留。

## 上传失败后的复核接管

任务进入 START 后，leader 为本轮预先分配唯一的独立 reviewer，核实它的 pane 与 Codex 会话 ID，并在自己的 Herdr pane 中运行 `python review_dispatch.py arm <run-dir> <task> <round> <leader-rollout.jsonl> <reviewer-pane> <reviewer-session>`。使用 scripts 目录中的脚本和真实绝对路径。START 必须登记实际 worker 的 pane 和 session_id。已有 WORKER_DONE 的运行可在确认没有已派发或正在执行的同轮复核后接入；已有 reviewer 时沿用原人。任何竞争注册都必须复用已有绑定，禁止发给第二个 reviewer。未接入的旧轮次沿用原流程。

绑定成功后，立即把本轮计划、授权范围和等待指令发给已绑定的 reviewer，同时把绑定状态告知 worker。reviewer 在自己的 pane 执行 `python review_dispatch.py wait <run-dir> <task> <round>`。使用默认 55 秒本地等待，工具单次等待覆盖该时长（最多 60 秒）。工具提前返回会话 ID 时接续同一进程。仅当进程返回 waiting 才静默续等，避免另查 pane、重复读取规则或重发 READY。worker 完成所有业务写入并持久化最终报告后，将完整 WORKER_DONE 事件从 stdin 传给 `python review_dispatch.py publish <run-dir> <task> <round>`，保留原有事件字段，附带注册身份、报告路径与文件 SHA-256（内容摘要）。轮次的 WORKER_DONE 只由该 worker 发布，随后向 leader 发送 `DONE`。遇到发布中断时以相同事件重试。

正常情况下 leader 核对 `DONE` 后执行 `python review_dispatch.py release <run-dir> <task> <round>`，在同一注册中放行复核。leader 不再次 record WORKER_DONE 或另派 reviewer。若 leader 最新回合因本机转发器上传请求体而明确返回 502/504，等待者从账本核对本轮 WORKER_DONE 和报告摘要后可自行接管。人工中断、正在执行、普通超时及旧轮次失败均不能触发。accepted 表示本会话取得复核任务，already_accepted 表示同一任务已登记，只核对并接续本会话尚未完成的工作。迟到的 release 复用同一收件记录。复核完成后的独立报告、`DONE`、收尾与后续步骤仍由原协议处理。

## 恢复

恢复 worker 使用单独的一次性会话，只读核对计划、事件、报告、当前文件和 Herdr 存活代理。通过短报文向 leader 报告活动身份、最大事件序号、已完成消息 ID、leader/owned pane、建议下一动作、对应任务 ID 和需复验项。用 `next` 检查未完成的反思或 STOP，并核对原派发身份和投递证据。状态写入、派发、业务修改和正式验收交给相应角色。不得把完整文件内容搬入报文。

崩溃前已持久化报告但缺 `DONE`：恢复 worker 校验身份、版本、完成性和进程结束后，发送明确 RECOVERED_DONE，leader 才记原完成事件。报告不完整、活动进程仍写入或无法验证则 BLOCKED/ORPHAN，不冒充 `DONE`。保留所有旧 leader，不关闭非本运行拥有的 pane。

## Windows

Herdr 服务端与 Codex 客户端权限须兼容，新会话优先使用同一普通用户。直接发送报文遇到 elevated-server `PermissionDenied`，核对命令前缀规则及双方权限。确认不匹配后上报一次通信阻塞，安排修复启动方式，禁止用 `require_escalated` 重试常规报文。

必须由提权服务端接收普通客户端时，仅在获批维护窗口显式选择 `--allow-unelevated-clients`，启用前用临时 pane 验证投递。服务端承载存活 leader 时严禁重启。

源 pane 位于项目目录且 `terminal.new_cwd` 为默认值 `follow` 时，使用 `herdr pane split --current --direction right --no-focus`，按布局可用 `down`。否则用 `--cwd` 指定已解析并加引号的绝对项目路径。
