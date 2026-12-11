# 辅助程序

`scripts/runtime.py` 使用 Python 标准库，不安装依赖，不启动代理，不关闭 pane，不读取业务源码。调用时用实际脚本路径替换下列简写。

```text
python runtime.py validate-json <execution-plan.json>
python runtime.py persist output.json
python runtime.py record .herdr-loop/R1
python runtime.py next <execution-plan.json> .herdr-loop/R1
python runtime.py next <execution-plan.json> .herdr-loop/R1 --decision
python runtime.py next <execution-plan.json> .herdr-loop/R1 --deferred
```

`persist` 从 stdin 接收 JSON，UTF-8 原子写入；默认拒绝覆盖，明确批准替换时加 `--replace`。仅 formatter/worker/reviewer 可用。

`record` 从 stdin 接收状态事件，新增不可变事件文件。leader 可用；它不读取计划、旧事件或报告。接收报文校验、重复报文去重及关闭保护由 leader 内存注册表执行。相同 event_id 的重复写入被拒绝，不产生第二个事件。

事件字段：run、event_id、seq、task、round、event；完成事件另含 report，REVIEW_DONE 另含 verdict。seq 由 leader 单调递增，恢复 worker 提供当前最大序号；并发 leader 禁止共同调度同一运行。

```json
{"run":"R1","event_id":"R1-T007-review-1","seq":3,"task":"T007","round":1,"event":"REVIEW_DONE","report":".herdr-loop/R1/T007/1/reviewer.json","verdict":"PASS"}
```

允许事件 START、WORKER_DONE、REVIEW_DONE、INVALIDATE。REVIEW_DONE verdict 为 PASS、FAIL、BLOCKED、TEMPORARY；TEMPORARY 必须带非空 authorization 和 allowed_dependents（允许临时调度的直接依赖任务 ID）。INVALIDATE 用于显式撤销失效证据。

`validate-json` 仅检查语法。技能入口读取内容判断是否包含已组织的执行步骤，合规计划直接使用原路径。

`next` 只给 worker/reviewer/恢复 worker 用。读取计划和事件，接受对象任务及现有 `[id,deps,op,check]` 条目。未知结构返回 BLOCKED，代理可静态适配或提出问题。reviewer 和恢复 worker 向 leader 提供下一任务 ID，worker 核对已派发步骤是否就绪。辅助程序不设 JSON schema 入场门禁。

`--decision` 从 stdin 接收一个尚未记录的 REVIEW_DONE/INVALIDATE 事件，在内存中预演下一步，供 reviewer 生成指令。`--deferred` 选择临时事项；正常执行结束后先输出 DEFERRED，不自动把临时项算通过。

helper 检查事件字段、事件顺序并计算依赖。计划结构由入口判定，执行授权来自用户，证据与最终验收由独立 reviewer 核对。FINAL_AUDIT 是派发最终验收的指令。

开始解决 TEMPORARY 时，helper 自动撤销其已通过的传递依赖任务；显式 INVALIDATE 同样传播。图外的共享文件、组合行为和证据影响仍由 reviewer 判断并补充失效事件，不能依靠图传播替代最终核对。

运行目录不自带旧授权。受当前环境约束时使用 pwsh 7 和非交互命令，多行 JSON 用单引号 Here-Doc 经 stdin 传递。关闭临时会话前按 ID 核对关闭范围，保护所有 leader 及其所在容器。worker/reviewer 需有本轮匹配的完成报文并停止写入，formatter 按交接协议关闭自己的专用窗口或标签页。
