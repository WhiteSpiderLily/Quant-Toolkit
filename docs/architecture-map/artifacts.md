# Artifact 证据系统架构

## 概要

- **范围**: `src/ai_quant_toolkit/artifacts/`，含 `_cli.py`、`_paths.py`、`_store.py`、`writer.py`；以及它挂载到顶层 CLI 的 `artifact run/agent/call` 子命令。
- **主责**: 把 agent/skill 执行证据（metrics、scripts、logs、agent summary）写入 project-local `.aiqt` run/call store，提供可复查、可复现的实验容器；与 primitive 计算结果分离，避免关键 claim 只存在于自然语言。
- **主导模型**: 调用驱动 + 状态驱动；CLI 子命令显式调用 `ArtifactStore` 方法，run/call status 决定后续写入是否允许。
- **关键边界**: 入站 `python -m ai_quant_toolkit artifact ...` 和 session cursor；出站 `.aiqt/runs/<run>/state.json`、`events.jsonl`、`<agent>/<skill>/<call>/manifest.json`、artifacts/code/logs/summary 文件。
- **风险/缺口**: 本地文件协议，无跨进程锁、权限隔离、远程同步；`writer.write_text_artifact()` 仍是兼容 helper，不做 path traversal 防护；`--content` 只接受内联短文本，不支持文件输入。

## 目录树

```text
src/ai_quant_toolkit/artifacts/
├── __init__.py
├── _cli.py        # artifact run/agent/call 子命令挂载到顶层 parser
├── _paths.py      # root 解析、ID 生成、slug/filename、sha256、jsonl helper、session hash
├── _store.py      # ArtifactStore: run/call/summary 生命周期、session cursor
└── writer.py      # 兼容 write_text_artifact(root, relative_path, content)

运行时落盘布局:
.aiqt/
├── runs/<run_id>/
│   ├── state.json                       # run status、title、时间戳
│   ├── events.jsonl                     # append-only 事件流
│   ├── <agent>/<agent>-summary.md       # agent 汇总
│   └── <agent>/<skill>/<call_id>/
│       ├── manifest.json                # call status、artifacts/code/logs 索引、sha256/size
│       ├── artifacts/                   # 数据、metrics
│       ├── code/                        # 脚本
│       └── logs/{stdout,stderr}.txt
└── sessions/<client>/<session_hash>.json   # session → write_run_id cursor
```

## 功能聚类

| 聚类 | 核心实体、状态迁移、协作触发点 | 边界、协议 | 资源调度、故障恢复 |
|------|----------------------------|------------|--------------------|
| Run 生命周期 | `ArtifactStore.create_run/use_run/close_run/reopen_run` 管理 `state.json` 和 session cursor；status ∈ {`in_progress`, `completed`, `stopped`}。 | `artifact run ...` CLI → `.aiqt/runs/<run_id>`、`.aiqt/sessions/<client>/<hash>.json`。 | project-local `.aiqt` 优先；显式 `--root` 写 `<root>/.aiqt`；home `.aiqt` 不被父级扫描命中；closed run 拒绝写入。 |
| Call 生命周期 | `create_call/write_call_file/append_log/complete_call/fail_call` 管理 call manifest；status ∈ {`in_progress`, `completed`, `failed`}。 | `.aiqt/runs/<run>/<agent>/<skill>/<call_id>/{manifest,artifacts,code,logs}`。 | safe slug + plain filename；artifact/code 默认拒绝覆盖；closed run 拒绝写入。`--content` 只接受内联短文本。 |
| Agent summary | `write_agent_summary` 写 `<agent>/<agent>-summary.md`，status ∈ {`in_progress`, `completed`, `stopped`}。 | agent summary Markdown + event。 | 同 agent summary 可覆盖；per-call evidence 保留在 manifest/events。 |
| Session cursor | `_session_key/_bind_session/resolve_run_id` 让 Codex/Claude session 省略 `--run-id`。 | env `CODEX_THREAD_ID`/`CLAUDE_CODE_SESSION_ID`，或显式 `--client --session-id`。 | 多 session 写入显式定位目标 run；避免 last-write-wins 覆盖其他助手状态。 |
| 兼容 writer | `write_text_artifact(root, relative_path, content)`。 | Python call → text file + ref dict。 | mkdir parents 后 write_text；不做 path traversal 防护。 |

## 架构图

```mermaid
graph TD
  ArtifactCLI["artifact CLI<br/>run/agent/call"] --> Root["resolve_artifact_root"]
  Root --> Store["ArtifactStore"]
  Store --> RunState["runs/<run>/state.json"]
  Store --> Events["runs/<run>/events.jsonl"]
  Store --> SessionCursor["sessions/<client>/<hash>.json"]
  Store --> CallManifest["<agent>/<skill>/<call>/manifest.json"]
  Store --> Evidence["artifacts / code / logs / summary"]
  SkillDoc["skill Artifact Protocol"] --> ArtifactCLI
```

## 模块协作

### 总纲

- **主驱动**: 调用驱动；artifact CLI 子命令显式调用 store 方法。
- **执行形态**: 同步本地文件读写；无后台任务、无远程通信。
- **扩展机制**: 新增子命令通过 `add_artifact_parser()` 挂载；store 方法扩展即能力扩展。
- **状态承载**: run `state.json`、call `manifest.json`、`events.jsonl`、session cursor JSON。
- **协议输出**: JSON payload、manifest entries（含 sha256/size）、append-only 事件流。
- **非主模型**: 不是远程对象存储、权限系统、任务调度器或消息总线。

### 主导模型

| 主导模型 | 适用路径 | 证据锚点 | 为什么是主导 |
|----------|----------|----------|--------------|
| 调用驱动 | artifact CLI 所有子命令 | `artifacts/_cli.py`、`_store.py` 各 method | caller 显式执行命令，store 方法同步完成并返回 payload。 |
| 状态驱动 | run/call 写入决策 | `ArtifactStore._ensure_writable_run`、`close_run/reopen_run`、`_set_call_status` | run/call status 决定后续写入、关闭、重开、收敛是否允许。 |

### 分析轴

| 主导模型 | 触发 | 所有权 | 传递 | 时序 | 反馈 |
|----------|------|--------|------|------|------|
| 调用驱动 | `artifact ...` 命令 | 目标 run/call | CLI args、agent/skill/call-id、content | 同步 | JSON payload、exit code、异常 |
| 状态驱动 | run/call state 变化 | `.aiqt` shared state | state/manifest JSON | 同步读改写 | 新状态、event、拒绝写入错误 |

### 辅助机制

| 辅助机制 | 作用 | 证据锚点 | 不是主导模型的原因 |
|----------|----------|----------|--------------------|
| session cursor | 让 skill 不传 `--run-id` 时解析当前 run。 | `ArtifactStore._session_key/_bind_session/resolve_run_id` | 只定位当前 run，不决定业务状态。 |
| `events.jsonl` append | 记录每次状态变化、文件写入、call 创建/完成/失败。 | `_paths.append_event` | audit trail，不驱动流程。 |
| sha256/size metadata | 给 reviewer/用户验证证据完整性。 | `_paths.file_sha256`、`write_call_file` | 验证 helper，不推进状态机。 |
| atomic JSON write | 防止并发/中断破坏 state/manifest。 | `_paths.atomic_write_json` | 写入安全，不决定业务语义。 |
| `write_text_artifact` | 兼容旧 caller 的极简写入路径。 | `writer.py` | 历史遗留 helper，不参与 run/call 状态机。 |

## 核心实体

| 实体 | 含义 | 存在理由 | 运行时物化 | 持久化/输出落点 | 生命周期 |
|------|------|----------|------------|-----------------|----------|
| `ArtifactStore` | project-local evidence store API。 | 让 skill 输出可复查证据，而不是只在自然语言中声明。 | Python object with root Path。 | `.aiqt/runs`、`.aiqt/sessions`。 | CLI 每次创建，读写当前 root。 |
| Run state | 一次研究/构建上下文。 | 聚合 agent summary、calls、events。 | `state.json` dict。 | `.aiqt/runs/<run_id>/state.json`。 | `in_progress → completed/stopped → in_progress` 可重开。 |
| Call manifest | 单个 agent+skill 调用证据索引。 | 记录 artifacts/code/logs 路径、sha256/size、status。 | `manifest.json` dict。 | `.aiqt/runs/<run>/<agent>/<skill>/<call>/manifest.json`。 | `in_progress → completed/failed`，完成/失败幂等。 |
| Event | append-only 状态变更记录。 | 审计与复查。 | JSONL 行。 | `.aiqt/runs/<run>/events.jsonl`。 | run 创建到关闭全程追加。 |
| Session cursor | session → 当前 write run 映射。 | 让多 session 写入显式定位 run，避免覆盖其他助手。 | JSON dict。 | `.aiqt/sessions/<client>/<hash>.json`。 | bind 时写入；resolve 时读取。 |
| Agent summary | 当前 run 内 agent 汇总。 | 让 reviewer/用户看到该 agent 综合结论。 | Markdown。 | `.aiqt/runs/<run>/<agent>/<agent>-summary.md`。 | 同 agent 可覆盖；per-call 证据留在 manifest/events。 |

## 状态迁移与协作触发点

| 实体/流程 | 状态载体/判定点 | 前置值/条件 | 控制流入口/协作触发点 | 后置值/结果 | 副作用/外部可见影响 |
|-----------|-----------------|---------------|----------|---------------|------------------------|
| artifact root resolve | cwd/home/explicit root | `--root` 或 project `.aiqt` | `resolve_artifact_root()` | root Path | run create 可创建 `.aiqt`；write 缺 root 报错 |
| run lifecycle | `state["status"]` | run 不存在或已存在 | `create_run/close_run/reopen_run` | in_progress/completed/stopped | state/events/session cursor 更新 |
| call lifecycle | manifest `status` | run 必须 in_progress | `create_call/complete_call/fail_call` | in_progress/completed/failed | manifest/events 更新；complete/fail 幂等 |
| evidence write | manifest artifacts/code/logs | run in_progress、filename safe、overwrite 合法 | `write_call_file/append_log` | manifest entry 更新 | 文件、sha256、size、event 可见 |
| agent summary | agent slug + status | run in_progress | `write_agent_summary` | summary file + status payload | `<agent>-summary.md` 覆盖，event 可见 |
| session bind | session key | client+session_id 或 env thread/session id | `_bind_session` | cursor JSON 写入、event 追加 | 多 session 写入显式定位 run |

```mermaid
stateDiagram-v2
  [*] --> RunInProgress: artifact run create
  RunInProgress --> CallInProgress: call create
  CallInProgress --> CallCompleted: call complete
  CallInProgress --> CallFailed: call fail
  RunInProgress --> RunCompleted: run close completed
  RunInProgress --> RunStopped: run close stopped
  RunCompleted --> RunInProgress: run reopen
  RunStopped --> RunInProgress: run reopen
  RunInProgress --> RunInProgress: write evidence / summary (rejected if closed)
```

## 边界与协议

| 模块 | 入站端口 | 出站端口 | 适配器 | 协议/数据 |
|------|----------|----------|--------|-----------|
| `artifacts/_cli.py` | `python -m ai_quant_toolkit artifact ...` | JSON/text、stderr | argparse、ArtifactStore | run/call/summary command args。 |
| `artifacts/_paths.py` | cwd/root/session IDs/names | safe Path/IDs/hash/events | Path、hashlib、jsonl | slug、filename、events JSONL。 |
| `artifacts/_store.py` | store method calls | files + payload dicts | filesystem | state.json、manifest.json、events.jsonl、sha256。 |
| `artifacts/writer.py` | Python call | text file/ref dict | Path | UTF-8 text。 |

## 资源调度

| 系统资源 | 使用位置 | 原因 | 调度/控制方式 | 风险与收敛 |
|----------|----------|------|---------------|------------|
| 磁盘 | `.aiqt/runs/<run>/...` | 证据持久化 | mkdir/write/append/replace | artifact/code 默认拒绝覆盖；closed run 拒绝写入；session cursor 避免覆盖其他 session。 |
| 调用栈 | artifact CLI | 同步完成命令 | direct function call | 大量 evidence 写入阻塞当前进程。 |
| CPU | sha256 计算 | 证据完整性 | 文件分块读 hash | 大 artifact hash 有成本，但本地同步收敛。 |
| 文件句柄 | logs append、events append | 持续追加 | `open("a")` + flush | append 模式不锁；多 session 并发写同一 run 无 OS 级互斥。 |

## 故障恢复

| 故障 | 恢复动作 | 终止原因/输出 |
|------|----------|---------------|
| 无 project-local `.aiqt` 或 session cursor | 先 `artifact run create` 或传 `--root/--run-id` | CLI return 1。 |
| artifact/code 同名已存在 | 用户明确替换时加 `--overwrite` | 默认 return 1。 |
| closed run 写入 | `artifact run reopen` 或新建 run | 写入被拒。 |
| unsafe filename/slug | safe_slug/safe_filename 拒绝 | CLI return 1。 |
| call status 非法 | `_set_call_status` 抛 `ValueError` | CLI return 1。 |
| legacy writer 目标不可写 | 异常冒泡 | caller 处理。 |

## 依赖

| 方向 | 依赖 | 说明 |
|------|------|------|
| 上游 | skill `Artifact Protocol`、用户脚本、agent controller | 通过 CLI 写证据。 |
| 下游 | filesystem、json/hashlib | state、manifest、events、hash。 |
| 平台 | env `CODEX_THREAD_ID`/`CLAUDE_CODE_SESSION_ID` | session cursor 自动绑定。 |

## 测试与缺口

- `tests/artifacts/test_paths.py` 覆盖 slug/filename、root 解析、session hash、jsonl helper。
- `tests/artifacts/test_store.py` 覆盖 run/call 生命周期、session cursor、overwrite 拒绝、manifest/event 记录、complete/fail 幂等。
- `tests/artifacts/test_artifact_cli.py` 覆盖 CLI roundtrip 与 session cursor。
- `tests/artifacts/test_writer.py` 覆盖兼容文本 writer。
- 缺口：本地文件协议不提供锁、权限隔离、远程同步或跨进程并发控制；legacy writer 仍不做路径安全检查；`--content` 不支持文件输入，长 Markdown/代码需走 skill 内部协议。

## 待确认

- 无。
