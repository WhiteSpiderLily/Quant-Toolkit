# Bundle 与 Artifact 架构图

## 概要

- **范围**: `src/ai_quant_toolkit/bundles/` package data、`scripts/build-bundles.py` 生成关系、`src/ai_quant_toolkit/artifacts/` run/call store 与兼容 `writer.py`。
- **主责**: 把 `plugins/vertical-plugins` skill 真源和 `plugins/agent-plugins` agent 声明生成可安装 bundle；把 agent/skill 执行证据写入 project-local `.aiqt` artifact run。
- **主导模型**: bundle 是扩展点驱动 + 构建调用驱动；artifact store 是调用驱动 + 状态驱动。
- **关键边界**: bundle 入站来自 plugin SSOT，出站为 Claude marketplace/Codex skills resources；artifact 入站为 CLI 命令/session cursor，出站为 `.aiqt/runs` state、manifest、events、artifacts/code/logs/summary。
- **风险/缺口**: `src/ai_quant_toolkit/bundles/` 是生成产物；同名 vertical skill 冲突构建失败；artifact 写入只接受 safe slug/plain filename，closed run 拒绝写入；旧 `write_text_artifact()` 仍是无路径防护的兼容 helper。

## 目录树

```text
src/ai_quant_toolkit/
├── bundles/
│   ├── data-source/                  # vertical bundle，仅 skills
│   ├── signal-research/              # vertical bundle，仅 skills
│   ├── strategy-research/            # vertical bundle，仅 skills
│   ├── signal-researcher/            # agent bundle，agents + skills
│   └── strategy-builder/             # agent bundle，agents + skills
└── artifacts/
    ├── _cli.py                       # artifact run/agent/call 子命令
    ├── _paths.py                     # root 解析、ID、slug/filename、jsonl helper
    ├── _store.py                     # ArtifactStore run/call/summary 生命周期
    └── writer.py                     # 兼容最小 write_text_artifact()

plugins/
├── vertical-plugins/*/skills/*       # skill 内容真源
└── agent-plugins/*/agents/*.md       # agent bundle manifest 真源
```

## 功能聚类

| 聚类 | 核心实体、状态迁移、协作触发点 | 边界、协议 | 资源调度、故障恢复 |
|------|----------------------------|------------|--------------------|
| Bundle 生成 | `AgentManifest`、`SkillSource`、`bundle.json`；agent bundle 的技能选择来自 `vertical-skills.json`；`build()` 先 preflight，再重建 `src/.../bundles`。 | plugin source tree -> package data。 | 构建期 hash 校验；同名 vertical skill、缺 `vertical-skills.json`、symlink/非普通文件 fail-fast。 |
| Agent/vertical bundle | `kind=agent` 有 `agents/*.md` + skills；`kind=vertical` 只有 skills。 | `bundle.json` schema：bundle/kind/plugin_name/skill_sources/agents/skills/version。 | installer 同步读取；未知 bundle 抛 `ValueError`。 |
| Artifact run store | `ArtifactStore.create_run/use_run/close_run/reopen_run` 管理 `state.json` 和 session cursor。 | `artifact run ...` CLI -> `.aiqt/runs/<run_id>`、`.aiqt/sessions/<client>/<hash>.json`。 | project-local `.aiqt` 优先；显式 `--root` 写 `<root>/.aiqt`；home `.aiqt` 不被父级扫描命中。 |
| Artifact call store | `create_call/write_call_file/append_log/complete_call/fail_call` 管理 call manifest。 | `.aiqt/runs/<run>/<agent>/<skill>/<call_id>/{manifest,artifacts,code,logs}`。 | safe slug + plain filename；artifact/code 默认拒绝覆盖；closed run 拒绝写入。`--content` 只接受内联文本，仅适合短且 shell-safe 的内容；不支持文件输入。 |
| Agent summary | `write_agent_summary` 写 `<agent>/<agent>-summary.md`。 | agent summary Markdown + event。 | 同 agent summary 可覆盖；per-call evidence 保留在 manifest/events。 |
| 兼容 writer | `write_text_artifact(root, relative_path, content)`。 | Python call -> text file + ref dict。 | mkdir parents 后 write_text；不做 path traversal 防护。 |

## 架构图

```mermaid
graph TD
  Vertical["plugins/vertical-plugins skills"] --> Build["scripts/build-bundles.py"]
  AgentPlugin["plugins/agent-plugins agents"] --> Build
  VSJ["vertical-skills.json<br/>agent skill selection"] --> Build
  Build --> Bundles["src/ai_quant_toolkit/bundles"]
  Bundles --> Manifest["bundle.json"]
  Bundles --> Resources["agents/*.md / skills/*"]
  Installer["installer"] --> Bundles
  Installer --> Claude["Claude marketplace"]
  Installer --> Codex["Codex agents/skills"]

  ArtifactCLI["artifact CLI"] --> Root["resolve_artifact_root"]
  Root --> Store["ArtifactStore"]
  Store --> RunState["runs/<run>/state.json"]
  Store --> Events["runs/<run>/events.jsonl"]
  Store --> CallManifest["<agent>/<skill>/<call>/manifest.json"]
  Store --> Evidence["artifacts / code / logs / summary"]
```

## 模块协作

### 总纲

- **主模型**: bundle 安装资源是扩展点驱动；bundle 生成和 artifact CLI 是调用驱动；run/call 写入受状态驱动约束。
- **执行形态**: 构建脚本同步重建 bundle；installer 同步复制资源；artifact CLI 同步写本地文件。
- **扩展机制**: Claude/Codex host 通过 agent/skill 文件加载能力；Python 包不解释 skill 内容。
- **状态承载**: `bundle.json`、agent/skill Markdown、`.aiqt` run `state.json`、call `manifest.json`、`events.jsonl`、session cursor。
- **协议输出**: platform extension files、artifact JSON payload、manifest entries、sha256/size metadata。
- **非主模型**: bundle 不是动态插件扫描系统；artifact store 不是远程对象存储、权限系统或任务调度器。

### 主导模型

| 主导模型 | 适用路径 | 证据锚点 | 为什么是主导 |
|----------|----------|----------|--------------|
| 调用驱动 | bundle build、artifact CLI | `scripts/build-bundles.py:build`、`artifacts/_cli.py` | caller 显式执行命令，函数同步完成并返回。 |
| 扩展点驱动 | bundle 安装资源 | `bundles/*/bundle.json`、`installer/claude.py`、`installer/codex.py` | installer 把资源投放到宿主扩展点，宿主后续加载。 |
| 状态驱动 | artifact run/call 写入 | `ArtifactStore._ensure_writable_run`、`close_run/reopen_run` | run/call 状态决定后续写入、关闭、重开是否允许。 |

### 分析轴

| 主导模型 | 触发 | 所有权 | 传递 | 时序 | 反馈 |
|----------|------|--------|------|------|------|
| 调用驱动 | `build-bundles.py` 或 `artifact ...` 命令 | 目标 bundle/run/call | CLI args、plugin paths、content | 同步 | return code、JSON payload、异常 |
| 扩展点驱动 | install 命令 | bundle/plugin/platform 扩展点 | package resource tree | 安装同步，宿主加载后续发生 | copied files、platform install status |
| 状态驱动 | run/call state 变化 | `.aiqt` shared state | state/manifest JSON | 同步读改写 | 新状态、event、拒绝写入错误 |

### 辅助机制

| 辅助机制 | 作用 | 证据锚点 | 不是主导模型的原因 |
|----------|------|----------|--------------------|
| `skill_sources` | 记录 skill 来自哪个 vertical。 | `bundles/*/bundle.json` | 只说明来源，不驱动安装。 |
| `vertical-skills.json` | agent bundle skill 选择源。 | `plugins/agent-plugins/*/vertical-skills.json` | 构建时读取，决定哪些 vertical skill 进入 agent bundle。 |
| prompt templates | skill-local executor/reviewer prompt 文件。 | `skills/*/<role>-prompt.md` | 构建时随 skill 目录作为普通资源复制，不单独处理。 |
| tree hash | 构建时验证复制前后内容一致。 | `scripts/build-bundles.py:tree_hash` | 质量门，不推进运行流程。 |
| session cursor | 让 skill 不传 `--run-id` 时解析当前 run。 | `ArtifactStore._session_key/_bind_session/resolve_run_id` | 只是定位当前 run，不决定业务状态。 |
| package-data 配置 | 保证 Markdown/JSON/TOML 入 wheel。 | `pyproject.toml` | 打包声明，不是运行时协作。 |

## 核心实体

| 实体 | 含义 | 存在原因 | 运行时物化 | 持久化/输出落点 | 生命周期说明 |
|------|------|----------|------------|-----------------|--------------|
| `bundle.json` | 每个 installable bundle manifest。 | installer 需要 kind/plugin/skills/agents/version。 | JSON dict -> `Bundle` dataclass。 | `src/ai_quant_toolkit/bundles/*/bundle.json`。 | build 生成，wheel 发布，install 读取。 |
| Agent bundle | 带 `agents/*.md` 的 host agent 包。 | Codex/Claude 需要 agent 配置和 skills。 | package resource tree。 | Claude plugin / Codex per-role agent TOML + shared skills dir。 | build 生成，install 投放。prompt templates（`executor-prompt.md`、`reviewer-prompt.md`）随 skill 目录作为普通 skill 资源复制。 |
| Vertical bundle | 不带 agent、只投放 skill 的能力包。 | 允许安装单一能力组。 | package resource tree。 | Claude plugin / Codex skills dir。 | build 生成，install 投放。 |
| `ArtifactStore` | project-local evidence store API。 | 让 skill 输出可复查证据，而不是只在自然语言中声明。 | Python object with root Path。 | `.aiqt/runs`、`.aiqt/sessions`。 | CLI 每次创建，读写当前 root。 |
| Run state | 一次研究/构建上下文。 | 聚合 agent summary、calls、events。 | `state.json` dict。 | `.aiqt/runs/<run_id>/state.json`。 | `in_progress -> completed/stopped -> in_progress` 可重开。 |
| Call manifest | 单个 agent+skill 调用证据索引。 | 记录 artifacts/code/logs、状态、sha256/size。 | `manifest.json` dict。 | `.aiqt/runs/<run>/<agent>/<skill>/<call>/manifest.json`。 | `in_progress -> completed/failed`，完成/失败幂等。 |

## 状态迁移与协作触发点

| 实体/流程 | 状态载体/判定点 | 前置值/条件 | 控制流入口/触发点 | 后置值/结果 | 副作用/外部可见影响 |
|-----------|-----------------|---------------|----------|---------------|------------------------|
| bundle build preflight | vertical index/agent manifest | plugin source 存在且无冲突 | `preflight()` | manifests + verticals | 冲突/缺失直接失败 |
| bundle resource read | manifest/resource path | package data 存在 | `load_bundle()`/`bundle_root()` | `Bundle` 和 Traversable root | 无 |
| platform copy | destination tree | install 开始，目标平台路径选定 | installer 调 `copy_resource_tree` | files copied | platform 目录新增/覆盖 managed 资源 |
| artifact root resolve | cwd/home/explicit root | `--root` 或 project `.aiqt` | `resolve_artifact_root()` | root Path | run create 可创建 `.aiqt`；write 缺 root 报错 |
| run lifecycle | `state["status"]` | run 不存在或已存在 | `create_run/close_run/reopen_run` | in_progress/completed/stopped | state/events/session cursor 更新 |
| call lifecycle | manifest `status` | run 必须 in_progress | `create_call/complete_call/fail_call` | in_progress/completed/failed | manifest/events 更新 |
| evidence write | manifest artifacts/code/logs | run in_progress、filename safe、overwrite 合法 | `write_call_file/append_log` | manifest entry 更新 | 文件、sha256、size、event 可见 |
| agent summary | agent slug + status | run in_progress | `write_agent_summary` | summary file + status payload | `<agent>-summary.md` 覆盖，event 可见 |

```mermaid
stateDiagram-v2
  [*] --> PackagedResource
  PackagedResource --> BundleLoaded: install reads bundle.json
  BundleLoaded --> PlatformCopied: installer copies resources
  PlatformCopied --> HostLoadable
  [*] --> RunInProgress: artifact run create
  RunInProgress --> CallInProgress: call create
  CallInProgress --> CallCompleted: call complete
  CallInProgress --> CallFailed: call fail
  RunInProgress --> RunCompleted: run close completed
  RunInProgress --> RunStopped: run close stopped
  RunCompleted --> RunInProgress: run reopen
  RunStopped --> RunInProgress: run reopen
```

## 边界与协议

| 模块 | 入站端口 | 出站端口 | 适配器 | 协议/数据 |
|------|----------|----------|--------|-----------|
| `scripts/build-bundles.py` | plugin source dirs | generated bundles | pathlib/shutil/json | `vertical-skills.json`、skills.txt、bundle.json。 |
| `bundles/` package data | installer resource read | copied resources | importlib.resources | JSON/Markdown/TOML package data。 |
| `artifacts/_cli.py` | `python -m ai_quant_toolkit artifact ...` | JSON/text、stderr | argparse、ArtifactStore | run/call/summary command args。 |
| `artifacts/_paths.py` | cwd/root/session IDs/names | safe Path/IDs/hash/events | Path、hashlib、jsonl | slug、filename、events JSONL。 |
| `artifacts/_store.py` | store method calls | files + payload dicts | filesystem | state.json、manifest.json、events.jsonl、sha256。 |
| `artifacts/writer.py` | Python call | text file/ref dict | Path | UTF-8 text。 |

## 资源调度

| 系统资源 | 使用位置 | 原因 | 调度/控制方式 | 风险与收敛 |
|----------|----------|------|---------------|------------|
| 磁盘 | bundle build/copy、artifact store | 安装资源和证据持久化 | reset/copy/write/append/replace | build 会重建 generated dirs；artifact/code 默认拒绝覆盖；closed run 拒绝写。 |
| 包资源 | `importlib.resources.files` | wheel 内读取 bundle | Traversable tree | package-data 遗漏会导致安装失败；tests 覆盖 manifest/installer。 |
| 调用栈 | build、install、artifact CLI | 同步完成命令 | direct function call | 大量文件复制阻塞当前进程。 |
| CPU | tree hash、sha256 | 构建/证据完整性 | 文件分块读 hash | 大 artifact hash 有成本，但本地同步收敛。 |

## 故障恢复

| 故障 | 恢复动作 | 终止原因/输出 |
|------|----------|---------------|
| agent bundle 缺失 `vertical-skills.json` 或配置为空 | 补 `vertical-skills.json` 和 skill 名列表 | build fail。 |
| vertical skill 同名冲突或缺失 | 保留单一 SSOT 或补 skill | build fail。 |
| bundle manifest 缺失 | `load_bundle` 抛 `ValueError` | 安装中断。 |
| package resource copy 失败 | 异常冒泡到 installer | 安装失败。 |
| artifact 无 project-local `.aiqt` 或 session cursor | 先 `artifact run create` 或传 `--root/--run-id` | CLI return 1。 |
| artifact/code 同名已存在 | 用户明确替换时加 `--overwrite` | 默认 return 1。 |
| closed run 写入 | `artifact run reopen` 或新建 run | 写入被拒。 |
| legacy writer 目标不可写 | 异常冒泡 | caller 处理。 |

## 依赖

| 方向 | 依赖 | 说明 |
|------|------|------|
| 上游 | plugin source、installer、agent skills、用户脚本 | 生成/读取 bundle 或写 artifact。 |
| 下游 | filesystem、importlib.resources、json/hashlib | 资源复制、manifest、hash、文本写入。 |
| 外部 | Claude/Codex host | 安装后的 bundle 由宿主加载。 |

## 测试与缺口

- `tests/scripts/test_build_bundles.py` 覆盖 agent/vertical bundle 生成、manifest、assets 复制、同名冲突、缺失 skill。
- `tests/installer/test_bundles.py` 和平台 installer tests 覆盖 bundle manifest 和复制路径。
- `tests/artifacts/test_paths.py`、`test_store.py`、`test_artifact_cli.py` 覆盖 root 解析、session cursor、run/call 生命周期、overwrite 拒绝、manifest/event 记录。
- `tests/artifacts/test_writer.py` 覆盖兼容文本 writer。
- 缺口：artifact store 是本地文件协议，不提供锁、权限隔离、远程同步或跨进程并发控制；legacy writer 仍不做路径安全检查。

## 待确认

- 无。
