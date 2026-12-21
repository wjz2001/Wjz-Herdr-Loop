# Herdr Loop

Herdr Loop 是一个在 [Herdr](https://github.com/herdrdev/herdr) 中运行的 Codex 技能。它按计划派发任务，由独立会话审查每轮改动，并定期只读检查任务进展和跨任务问题。报告和状态写入项目目录，供中断后核对和恢复。适合有明确依赖、逐项验收条件或需要多轮修复的项目计划。

## 准备环境

- 将本目录作为一个完整的技能目录放入 Codex 的技能搜索路径，保留 `SKILL.md`、`references/` 和 `scripts/` 的相对位置。例如，本地 Codex 技能目录可使用 `~/.codex/skills/herdr-loop/`。
- 在 Herdr 的项目工作区内启动 Codex。技能入口要求 `HERDR_ENV=1`，并通过 `herdr --skill` 读取与安装版本匹配的指导。
- 辅助脚本需要 Python 3，仅使用标准库。Windows 命令示例适用于 PowerShell 7。

## 快速开始

在 Codex 对话中输入以下提示，将路径换成项目中的实际文件。

```text
$herdr-loop 按 plans/execution-plan.json 开始工作
```

- JSON 可以解析且包含能直接识别的执行步骤和任务 ID 时，沿用原文件路径，在获得实施授权后启动或复用本次运行的 leader。
- Markdown、自然语言、尚未组织成执行步骤的 JSON 会交给独立的 formatter。它先提交转换提案，获批后写入并校验 JSON，再请你选择「立即开始工作」或「仅保留已格式化的计划文件」。覆盖原文件需要明确授权。
- 计划入口按内容判断。可识别计划中的依赖环、缺失资料等问题并进入阻塞处理流程。加载技能本身不会启动任务。

恢复项目中断的运行时，在同一项目工作区输入：

```text
$herdr-loop 继续上次工作
```

只有一条明确的未完成运行时，技能会启动新的只读恢复会话，核对证据和未处理的反思。有多条候选运行时，会请你指定。原 leader 仍存活时继续复用它，确认原会话已丢失后才创建恢复用 leader。实施范围以当前授权为准。

## 计划示例

下面的计划先修正空输入处理，再补充依赖该行为的调用说明。每步有稳定 ID、依赖、写入范围和可核对的验收条件。

```json
{
  "tasks": [
    {
      "id": "T1",
      "goal": "修正解析器对空输入的处理",
      "deps": [],
      "write_scope": ["src/parser.py"],
      "acceptance": ["空输入返回空结果", "现有解析测试通过"]
    },
    {
      "id": "T2",
      "goal": "补充空输入的调用说明",
      "deps": ["T1"],
      "write_scope": ["docs/parser.md"],
      "acceptance": ["示例与当前实现一致"]
    }
  ]
}
```

任务对象还可用 `source_refs` 和 `requirement_ids` 追踪原始要求。入口允许其他能识别步骤的结构。调度辅助程序直接支持 `tasks` 下的对象条目和 `[id, deps, op, check]` 四元组。

## 角色与执行流程

| 角色 | 职责 |
| --- | --- |
| Formatter | 一次性的独立会话。在专用 Herdr 窗口或标签页转换一个计划。选择执行时，在专用容器之外创建 leader，收到对应的 READY 后结束自己的会话。 |
| Leader | 在工作区内持续驻留。按任务 ID 派工、校验完成消息、追加状态记录、管理本次运行的临时会话。根据计划、适用规则和调度状态协调各角色。 |
| Worker | 一次性的独立会话。每个新会话只负责一个步骤或一轮修复。核对授权和依赖，记录验证结果，写完报告后发出 Done。 |
| Reviewer | 一次性的独立会话。每个新会话只负责一次审查。直接核对原计划、实际改动、证据，按授权独立验证并给出结论。 |
| task-reflector | 一次性的独立只读会话。只检查当前任务的方向是否有误、是否在重复试错、根因是否有证据支持。发现指向前序任务的线索时，报告给 leader。 |
| global-reflector | 一次性的独立只读会话。同时检查至少两个任务，核对任务间的依赖，识别共性问题，并追查根因是否出在前序任务。 |
| 恢复 Worker | 用一次性只读会话核对报告、事件、当前文件、代理状态，向 leader 返回可恢复的证据和下一步，然后销毁。 |

1. Leader 派发就绪任务，新 worker 在编辑前发送 START。
2. 收到 `START` 后，leader 为本轮预先绑定一名独立 reviewer。Worker 完成写入后发布 `WORKER_DONE` 并发送 Done，leader 核验后放行复核。遇到协议规定的本机转发器上传失败时，已绑定的 reviewer 可核对完成事件和报告摘要后接管。未绑定的轮次由 leader 核验 Done 并记录 `WORKER_DONE` 后再派 reviewer。
3. Reviewer 独立审查并提交报告。Leader 记录 `REVIEW_DONE` 后优先检查到期反思，再按结论派工。每个任务每累计五次有效审查触发一次任务级反思。全局窗口累计至少五次有效审查且覆盖至少两个任务时触发全局反思。两者同时到期时先处理任务级反思。
4. 正常队列结束后处理剩余临时事项，并重新核对受影响的任务。全部处理完毕后，派发独立的最终验收 `FINAL_AUDIT`。
5. 最终验收核对需求覆盖、当前文件版本、组合行为。发现缺口时重新进入修复与审查流程。Leader 汇报结论后继续驻留。

| 结论或事件 | 含义 |
| --- | --- |
| `DONE` | 本轮报告已持久化，发送方已结束本轮写入。 |
| `PASS` | 独立审查确认本轮有足够证据通过。 |
| `FAIL` | 需要下一轮修复。如有到期反思，先处理反思。 |
| `BLOCKED` | 当前任务缺少实施或验收条件。其他就绪任务仍可推进。 |
| `TEMPORARY` | 依据本次明确授权，允许指定的直接依赖任务临时调度，临时事项仍需补验。 |
| `INVALIDATE` | 撤销失效证据，受影响的任务需要重新核对。 |
| `FINE` | 反思通过，leader 核验并记录后继续调度。 |
| `STOP` | 反思发现问题，暂停整个运行的常规派工。完成定向处置并通过独立复核后恢复。 |

## 运行记录与恢复

每次运行在项目中使用 `.herdr-loop/<run-id>/`，追加事件位于 `events/`，每轮 worker 和 reviewer 将报告写到各自路径，最终验收另有独立报告。角色间传递任务 ID、轮次、报告路径、调度结论，详细证据留在本地。

消息丢失或等待超时后，先检查 Herdr 状态。若报告已经写完但 Done 丢失，恢复 worker 会核对报告完整性、文件版本、身份、进程是否停止。核对通过后才向 leader 补发恢复报文。证据不足或旧进程仍可能写入时，该轮保持阻塞或标记异常，避免新旧会话同时改动文件。

## 辅助命令与测试

从技能目录运行以下示例。调用时替换为实际计划和项目运行目录。

```powershell
python scripts/runtime.py validate-json plans/execution-plan.json
python scripts/runtime.py next plans/execution-plan.json .herdr-loop/R1
python -m unittest discover -s scripts
```

- `validate-json` 检查 JSON 语法。步骤识别和实施授权由技能入口处理。
- `persist` 从标准输入接收 JSON，以 UTF-8 原子写入，默认拒绝覆盖。明确批准覆盖后可使用 `--replace`。
- `record` 从标准输入接收状态事件并追加文件，拒绝重复事件 ID。
- `next` 根据任务和事件计算下一步。`--decision` 从标准输入接收拟议事件以预演调度，`--deferred` 选择待处理的临时事项，`--reflection-fix <task>` 选择已记录 `STOP` 涉及且依赖就绪的定向修复任务。

`review_dispatch.py` 提供 `arm`、`publish`、`release`、`wait`，分别用于绑定复核会话、发布完成事件、放行复核和等待交接。具体调用条件见 [复核接管协议](references/protocol.md#上传失败后的复核接管)。Herdr 会话由对应角色管理。实际实施遵守项目规则与本次授权。技能默认不执行 `git add`、提交、部署、依赖安装。

## 常见问题

- **提示缺少 `HERDR_ENV=1`**。在 Herdr 的目标项目工作区内重新打开 Codex，再调用技能。
- **Windows 下 Herdr 命令被拒绝**。查看当前版本的子命令帮助，使用实际窗格 ID 和解析后的绝对路径直接调用，再核对 Codex 命令规则与 Herdr 服务的运行权限。
- **任务报告已写入但迟迟未派工**。报告写入和完成消息是两个步骤。技能会检查当前轮次的完成消息及代理状态，必要时通过只读恢复核对。

## 文件索引

- [SKILL.md](SKILL.md) 定义技能入口和执行规则。
- [角色协议](references/protocol.md) 说明报文、交接、审查与恢复。
- [辅助程序说明](references/helper.md) 说明命令、事件和调用权限。
- [调度脚本](scripts/runtime.py) 与 [调度测试](scripts/test_runtime.py) 实现并验证状态计算。
- [复核交接脚本](scripts/review_dispatch.py) 与 [复核交接测试](scripts/test_review_dispatch.py) 实现并验证绑定、放行与接管。
- [Codex 界面配置](agents/openai.yaml) 定义技能展示名称、简介和默认提示。

更新技能行为时，请同步核对入口说明、角色协议、README 中的示例。修改调度脚本后可运行上面的单元测试。
