# 辅助程序

仅查当前命令。用实际脚本路径替换简写。pwsh 7 非交互调用，多行 JSON 用单引号 Here-Doc 经 stdin 传递。命令结果为单行 JSON，直接使用字段，省略复述。长日志存本地，仅提取退出码、证据路径和必要错误。旧运行目录不能提供授权。

## validate-json

`python runtime.py validate-json <plan>` 仅检查语法。入口按内容识别执行步骤，合规计划直接使用原路径。

## persist

`python runtime.py persist <path>` 从 stdin 接收 JSON，UTF-8 原子写入。默认拒绝覆盖，明确批准替换时加 `--replace`。仅 formatter/worker/reviewer 可用。

## record

`python runtime.py record <run-dir>`

`record` 从 stdin 接收状态事件，新增不可变事件文件。leader 可用；它不读取计划、旧事件或报告。接收报文校验、重复报文去重及关闭保护由 leader 内存注册表执行。相同 event_id 的重复写入被拒绝，不产生第二个事件。

事件字段：run、event_id、seq、task、round、event；完成事件另含 report，REVIEW_DONE 另含 verdict。seq 由 leader 单调递增，恢复 worker 提供当前最大序号；并发 leader 禁止共同调度同一运行。

```json
{"run":"R1","event_id":"R1-T007-review-1","seq":3,"task":"T007","round":1,"event":"REVIEW_DONE","report":".herdr-loop/R1/T007/1/reviewer.json","verdict":"PASS"}
```

允许事件 START、WORKER_DONE、REVIEW_DONE、INVALIDATE。REVIEW_DONE verdict 为 PASS、FAIL、BLOCKED、TEMPORARY；TEMPORARY 必须带非空 authorization 和 allowed_dependents（允许临时调度的直接依赖任务 ID）。INVALIDATE 用于显式撤销失效证据。

## next

`python runtime.py next <plan> <run-dir> [--decision] [--deferred]`

`next` 只给 worker/reviewer/恢复 worker 用。读取计划和事件，接受对象任务及现有 `[id,deps,op,check]` 条目。未知结构返回 BLOCKED，代理可静态适配或提出问题。reviewer 和恢复 worker 向 leader 提供下一任务 ID，worker 核对已派发步骤是否就绪。辅助程序不设 JSON schema 入场门禁。

`--decision` 从 stdin 接收一个尚未记录的 REVIEW_DONE/INVALIDATE 事件，在内存中预演下一步，供 reviewer 生成指令。`--deferred` 选择临时事项；正常执行结束后先输出 DEFERRED，不自动把临时项算通过。

用返回的 action、task、round、max_seq 等字段判断调度。按需读取对应事件，避免回显完整历史。FINAL_AUDIT 仅指示派发最终验收，独立 reviewer 核对证据。

开始解决 TEMPORARY 时，helper 自动撤销其已通过的传递依赖任务；显式 INVALIDATE 同样传播。图外的共享文件、组合行为和证据影响仍由 reviewer 判断并补充失效事件，不能依靠图传播替代最终核对。

## wait

仅已绑定 reviewer 在自己的 pane 运行 `python review_dispatch.py wait <run-dir> <task> <round>`。默认本地轮询最多 55 秒，工具等待设置为 55–60 秒。waiting 静默续等，accepted 或 already_accepted 按协议处理，blocked 上报原因。绑定、发布和放行见 [复核接管](protocol.md#上传失败后的复核接管)。
