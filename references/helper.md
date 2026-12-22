# 辅助程序

仅查当前命令。用实际脚本路径替换简写。pwsh 7 非交互调用，多行 JSON 用单引号 Here-Doc 经 stdin 传递。命令结果为单行 JSON，直接使用字段，省略复述。长日志存本地，仅提取退出码、证据路径和必要错误。旧运行目录不能提供授权。

## validate-json

`python runtime.py validate-json <plan>` 仅检查语法。入口按内容识别执行步骤，合规计划直接使用原路径。

## persist

`python runtime.py persist <path>` 从 stdin 接收 JSON，UTF-8 原子写入。默认拒绝覆盖，明确批准替换时加 `--replace`。仅 formatter/worker/reviewer 可用。

## record

`python runtime.py record <run-dir>`

`record` 从 stdin 接收状态事件，新增不可变事件文件。leader 可用；它不读取计划、旧事件或报告。接收报文校验、重复报文去重及关闭保护由 leader 内存注册表执行。相同 event_id 的重复写入被拒绝，不产生第二个事件。

事件字段为 run、event_id、seq、task、round、event。worker 结果由 `publish` 写入，包含 report、report_sha256 和会话身份。WORKER_DONE 还需 `ready_for_review: true`。WAITING_USER 另含 reason_key、reason、restore_condition。leader 为 worker 结果预留 START 的下一序号，结果入账后再追加事件。同一运行只由一个 leader 调度。

```json
{"run":"R1","event_id":"R1-T007-review-1","seq":3,"task":"T007","round":1,"event":"REVIEW_DONE","report":".herdr-loop/R1/T007/1/reviewer.json","verdict":"PASS"}
```

REVIEW_DONE 的 verdict 为 PASS、FAIL、BLOCKED 或 TEMPORARY。TEMPORARY 须有 authorization 和非空 allowed_dependents（可临时调度的直接依赖 ID）。INVALIDATE 撤销失效证据。

USER_WAIT_UPDATE 使用原等待的 task、round 和 wait_event_id。action 可为 ASK（另含 Unix 秒 `asked_at`）、SUSPEND、CANCEL 或 RESUME（另含 `user_decision`）。相同未解决原因的 ASK 只记一次。恢复后的 START 使用下一轮及同一决定。WAITING_USER 和 WORKER_BLOCKED 都不计入审查或反思。

REFLECTION_DONE 由 leader 在核验回报后写入。task、round 来自触发反思的 REVIEW_DONE，另记其序号 review_seq、scope（`task` 或 `global`）和 verdict（`FINE` 或 `STOP`）。STOP 另记 reason、affected_tasks、证据和下一步。事件 ID 绑定本次派发，复核用新派发 ID，沿用原 review_seq。

## next

`python runtime.py next <plan> <run-dir> [--decision] [--deferred] [--reflection-fix <task>]`

`python runtime.py manifest <plan> <run-dir> [--task <task>]`

`next` 读取计划和事件，接受对象任务和 `[id,deps,op,check]` 条目。leader 在结果或反思入账及恢复时核对调度。worker 和恢复 worker 按需核对派发状态。未知结构返回 BLOCKED，由当前角色静态适配或澄清。

`--decision` 从 stdin 接收尚未记录的 REVIEW_DONE 或 INVALIDATE，在内存中预演。常规审查直接回传结论，由 leader 入账后计算下一动作。`--deferred` 选择临时事项，正常阶段完成后先输出 DEFERRED。

`manifest` 将短任务数据和状态写入 `manifests/run.json` 或任务哈希文件。plan hash 和最大事件序号相同时自动复用。回显只含路径及元数据，派工发送 `manifest_path` 后按需读取对应字段。

按 `next` 的 action、task、round、max_seq 调度。只在需要时读取原事件。`waiting_users` 仅返回需 ASK 或 SUSPEND 的等待项，可以与 NEXT、REFLECT 或 REFLECTION_BLOCKED 同时出现。WAITING_USER 与 SUSPENDED 保持未完成。FINAL_AUDIT 由独立 reviewer 核对证据。

REFLECT 和 REFLECTION_BLOCKED 优先于常规下一动作。`reflection` 提供 scope、task、round、from_seq、review_seq，全局窗口另有 number。两个序号均含边界，任务级进一步按 task 筛选，全局检查窗口内多个任务。REFLECTION_BLOCKED 还包含已入账的 stop。仅处理已记录 STOP 时使用 `--reflection-fix <task>`，它只选择该 STOP 列明且依赖就绪的指定任务，常规调度仍暂停。

开始解决 TEMPORARY 时，helper 自动撤销其已通过的传递依赖任务；显式 INVALIDATE 同样传播。图外的共享文件、组合行为和证据影响仍由 reviewer 判断并补充失效事件，不能依靠图传播替代最终核对。

## wait

仅绑定的 reviewer 可执行 `python review_dispatch.py wait <run-dir> <task> <round>`。blocked 上报原因。其余结果及绑定、发布、恢复、放行见 [绑定与复核交接](protocol.md#绑定与复核交接)。
