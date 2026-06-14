# AI Quant Toolkit 架构总览

## 概要

- **范围**: `src/ai_quant_toolkit/` Python 包（计算 primitive、数据接入、artifact 证据、运行时 CLI 与 installer）、`plugins/`（vertical + agent plugin SSOT）、`scripts/`（build 与 release 工具链）。本文档是这五条主线的入口，详细行为在各模块文档。
- **主责**: 给 Claude Code/Codex 插件技能提供可安装 bundle、运行时发现、数据获取诊断、可复现证据落盘和确定性量化计算 primitive；不实现交易工作站、agent loop 调度器、MCP server、数据仓库或完整回测引擎。
- **主导模型**: 计算核心是数据驱动；数据接入是调用驱动 + 显式 provider 适配；运行时 CLI 与安装分发是调用驱动 + 扩展点驱动；artifact 证据系统是调用驱动 + 状态驱动；插件系统是扩展点驱动 + 构建调用驱动同步。
- **关键边界**: 入站为 `python -m ai_quant_toolkit ...`、Python import、`plugins/` 源编辑；出站为本地文件、平台 CLI、可选数据 SDK/API、JSON/CSV/Markdown/JSONL 输出。
- **风险/缺口**: `src/ai_quant_toolkit/bundles/` 是生成资源，技能内容真源在 `plugins/vertical-plugins`；live provider 状态只在 `data doctor --probe` 时探测；artifact store 是本地文件协议，无跨进程锁；CLI 不提供 PATH-level console script。

## 目录树

```text
Quant-Toolkit/
├── src/ai_quant_toolkit/
│   ├── __main__.py / _cli.py / _doctor.py / _pol_cli.py    # 顶层 CLI、诊断、PoL 入口
│   ├── _registry.py / _primitive_schemas.py                # primitive 注册表 + schema SSOT
│   ├── statistics/ factors/ backtest/                      # 计算 primitive（纯函数）
│   ├── data/                                               # OHLCV 数据 CLI、provider、credential、probe、标准化
│   ├── artifacts/                                          # run/call evidence store、events、summary、兼容 writer
│   ├── installer/                                          # Claude/Codex 安装器、bundle 加载、AIQT_MANAGED marker
│   └── bundles/                                            # 打包到 wheel 的 agent/vertical bundle 资源（生成）
├── plugins/
│   ├── vertical-plugins/                                   # skill 内容真源
│   └── agent-plugins/                                      # agent bundle 声明 + vertical-skills.json
├── scripts/
│   ├── build-bundles.py                                    # plugin SSOT → bundle 同步 + primitive 资产生成
│   └── bump-version.py                                     # 版本号同步 + post-bump build 校验
└── tests/                                                  # 按 src 子模块 + scripts/validation 组织
```

## 功能聚类总览

| 聚类 | 模块文档 | 核心实体、状态迁移、协作触发点 | 边界、协议 | 资源调度、故障恢复 |
|------|----------|----------------------------|------------|--------------------|
| 计算 primitive 核心 | [computation-core.md](computation-core.md) | `REGISTRY`/`PRIMITIVE_SCHEMAS`、statistics/factors/backtest 纯函数；空输入返回零值或抛 `ValueError`。 | 入站 Python import 或 `primitives list`；出站 pandas 对象、dict/list、schema JSON。 | 同步纯函数；无 IO；schema 与 registry 不一致 fail-fast。 |
| Artifact 证据系统 | [artifacts.md](artifacts.md) | `ArtifactStore`、run/call manifest、events、session cursor；run/call 状态机控制写入。 | 入站 `artifact run/agent/call`；出站 `.aiqt` state/manifest/events/files。 | 本地文件协议；默认拒绝覆盖；closed run 拒绝写入；session cursor 避免覆盖其他 session。 |
| 数据接入 | [data-access.md](data-access.md) | `DataResult`/`DataProviderError`/`normalize_ohlcv`/provider client；`cmd_fetch_ohlcv` 从 symbol/input 到 CSV + metadata。 | 入站 `data sources/doctor/credentials/fetch ohlcv`；出站本地 CSV/metadata、provider SDK/API。 | provider 逐 symbol 同步调用；局部失败返回 partial exit 2；probe 5s endpoint timeout、15s 总预算。 |
| 插件系统 | [plugins.md](plugins.md) | vertical skill 真源、agent controller 协议、`vertical-skills.json`、build-bundles 同步、`bundle.json`。 | 入站 skill/agent Markdown 编辑；出站 generated bundle + 同步副本。 | tree_hash 校验；同名 vertical skill 冲突 fail-fast；hooks 当前为空且不复制。 |
| 运行时 CLI 与安装分发 | [runtime-distribution.md](runtime-distribution.md) | `main()`/`build_parser`、`Bundle`/`ManagedMarker`、Claude marketplace、Codex agent TOML、`bump-version`。 | 入站 argv、install/uninstall 参数；出站 stdout/stderr、`python_path`、平台文件、`claude` subprocess。 | 单进程同步；import/platform/marker 失败返回非零；Codex project scope 硬禁用。 |

```mermaid
graph TB
  User["用户/宿主 agent"] --> CLI["__main__ / _cli"]
  CLI --> Doctor["_doctor"]
  CLI --> DataCLI["data/_cli"]
  CLI --> Installer["installer"]
  CLI --> Registry["_registry / _primitive_schemas"]
  DataCLI --> Providers["local-file / akshare / tushare / mootdx"]
  Providers --> Normalize["normalize_ohlcv"]
  Installer --> Bundles["bundles package resources"]
  Installer --> Platforms["Claude marketplace / Codex files"]
  Registry --> Primitives["statistics / factors / backtest"]
  CLI --> Artifacts["artifacts CLI / ArtifactStore"]
  Primitives --> Artifacts
  Plugins["plugins/ SSOT"] --> BuildScript["scripts/build-bundles.py"]
  BuildScript --> Bundles
  Bundles --> Installer
```

## 模块协作

### 总纲

- **主驱动**: 调用驱动是全局主轴；CLI 显式选择命令函数、provider、安装平台和 bundle。
- **执行形态**: 单进程同步执行；只有 provider probe 用短生命周期线程池包住 endpoint 调用。
- **扩展机制**: 新能力优先扩展边缘（host、provider、skill、build script、报告模板），不扩大 central orchestrator；bundle 资源安装到宿主平台后成为 agent/skill 扩展点。
- **状态承载**: `AIQT_HOME` 下的 `python_path`、`credentials.json`、`cache/provider_health.json`，平台安装目录的 `AIQT_MANAGED` marker，project-local `.aiqt` run/call state，bundle `version` 字段。
- **协议输出**: stdout/stderr、JSON payload、CSV、metadata JSON、Markdown skill/agent 文件、本地 artifact state/manifest/events/files。
- **非主模型**: 不是事件总线、消息队列、后台 scheduler、自动 provider router 或交易执行系统。

### 主导模型

| 主导模型 | 适用路径 | 证据锚点 | 为什么是主导 |
|----------|----------|----------|--------------|
| 调用驱动 | 顶层 CLI、data CLI、doctor、primitive registry、installer、bump-version | `_cli.py:build_parser/main`、`data/_cli.py:cmd_fetch_ohlcv`、`_registry.py:REGISTRY`、`installer/*.py`、`scripts/bump-version.py` | caller 通过命令和参数选择目标函数；函数 return/exit code 决定下一步。 |
| 扩展点驱动 | Claude/Codex bundle 安装；vertical skill → agent bundle 装配 | `installer/claude.py:generate_marketplace/install`、`installer/codex.py:render_role_toml/install`、`scripts/build-bundles.py`、`bundles/*/bundle.json` | 安装器/构建脚本把静态资源放到宿主平台约定扩展点；宿主后续加载 agent/skill。 |
| 数据驱动 | OHLCV 标准化与研究 primitive | `data/normalization.py:normalize_ohlcv`、`statistics/*`、`factors/*`、`backtest/*` | DataFrame/Series 到达后沿固定处理函数转换，输出继续作为研究输入。 |
| 状态驱动 | artifact run/call 写入 | `artifacts/_store.py:close_run/reopen_run/_ensure_writable_run` | run/call 状态决定写入、关闭、重开是否允许。 |

### 分析轴

| 主导模型 | 触发 | 所有权 | 传递 | 时序 | 反馈 |
|----------|------|--------|------|------|------|
| 调用驱动 | CLI caller 或 Python caller | 显式子命令/函数名/provider 名 | argparse namespace、函数参数 | 同步 | return int、异常、stdout/stderr、数据对象 |
| 扩展点驱动 | `install` caller、构建脚本、宿主平台加载 | 平台 marketplace、agent TOML、skills 目录、bundle manifest | bundle resources、manifest、marker | 安装/构建同步；加载由宿主决定 | 平台文件、subprocess return code、生成目录 |
| 数据驱动 | 数据读取或 provider 返回 | 固定下游 normalizer/primitive | DataFrame/Series/dict | 同步批处理 | 标准 DataFrame、summary dict、CSV/metadata |
| 状态驱动 | artifact state change | `.aiqt` shared state | state/manifest JSON | 同步读改写 | 新状态、event、拒绝写入错误 |

### 辅助机制

| 辅助机制 | 作用 | 证据锚点 | 不是主导模型的原因 |
|----------|----------|----------|--------------------|
| `DataProviderError.fallback_options` | 把失败原因和候选 fallback 交给 LLM/用户判断。 | `data/types.py:DataProviderError`、provider `fetch_ohlcv` | 不自动推进下一 provider；只承载建议。 |
| `AIQT_MANAGED` marker | 保护安装器只覆盖/删除 AIQT 管理目录。 | `installer/markers.py`、`installer/codex.py` | 是安全约束，不决定业务流程。 |
| `data doctor` probe cache | 保存 provider endpoint 探测结果。 | `data/_probe.py:data_doctor_status/run_probe` | 默认 doctor 只读 cache；cache stale 只影响状态展示。 |
| artifact session cursor | 让 Codex/Claude session 省略 `--run-id` 写当前 run。 | `artifacts/_store.py:resolve_run_id` | 只定位当前 run，不决定数据或研究语义。 |
| `vertical-skills.json` | agent bundle skill 选择源。 | `plugins/agent-plugins/*/vertical-skills.json` | 构建时读取，决定哪些 vertical skill 进入 agent bundle。 |
| `tree_hash` / post-sync hash | 构建时验证复制前后内容一致。 | `scripts/build-bundles.py:tree_hash` | 质量门，不推进运行流程。 |

## 模块文档索引

| 模块 | 文档 | 语言/技术 | 说明 |
|------|------|-----------|------|
| 计算 primitive 核心 | [computation-core.md](computation-core.md) | Python pandas/numpy | statistics/factors/backtest 纯函数、`REGISTRY`、`PRIMITIVE_SCHEMAS`、`primitives list`。 |
| Artifact 证据系统 | [artifacts.md](artifacts.md) | Python filesystem/json/hashlib | `.aiqt` run/call evidence store、session cursor、events、兼容 writer。 |
| 数据接入 | [data-access.md](data-access.md) | Python pandas、optional SDK | OHLCV 标准化、provider、credential、probe、fetch CLI、data-access skill。 |
| 插件系统 | [plugins.md](plugins.md) | Markdown/JSON/plain-text manifest、Python 构建 | vertical skill 真源、agent controller 协议、build-bundles 同步、bundle manifest。 |
| 运行时 CLI 与安装分发 | [runtime-distribution.md](runtime-distribution.md) | Python argparse/importlib.resources/subprocess | 顶层 CLI、doctor、env、primitives、Claude/Codex installer、bundle 加载、bump-version。 |

## 跨聚类流程

| 流程 | 协作触发点 | 跨聚类路径 | 状态变化 | 失败/恢复 |
|------|----------|------------|----------|-----------|
| 安装 bundle | `python -m ai_quant_toolkit install ...` | CLI → onboarding → installer → bundles → platform files/CLI | 未安装 → platform 文件/marketplace 存在；`python_path` 写入 | import 失败返回 1；Claude CLI 缺失/失败输出重试命令；Codex unmanaged 目标抛错。 |
| 构建 bundle | `scripts/build-bundles.py` | plugin SSOT → vertical index → agent manifest → staging sync → package bundle | skill 目录 hash → generated bundle + 同步副本 + `assets/primitives.json` | 同名 skill、缺 manifest、symlink、post-sync hash mismatch 均 fail-fast。 |
| 获取 OHLCV | `data fetch ohlcv` | CLI → data CLI → provider → normalizer → output writer | symbols 未处理 → successes/errors → CSV + metadata 或 JSON 错误 | 无 symbol、输出存在、provider 全失败返回 1；部分成功返回 2 并写 partial metadata。 |
| provider 诊断 | `data doctor [--probe]` | data CLI → probe/cache → credentials/package checks | cache 缺失/旧值 → status JSON；probe 写 cache | endpoint 超时/异常记录到 `probe_errors`；默认不刷新网络状态。 |
| primitive 发现 | `primitives list` | CLI → registry → import module → inspect docstring | registry entry → dict rows | import/docstring 缺失由测试覆盖；运行时异常会中断列表生成。 |
| artifact evidence 写入 | `artifact run/call/agent ...` | CLI → artifact root resolver → ArtifactStore → `.aiqt/runs` | run/call in_progress → manifest/files/events/summary 或 closed/stopped | 缺 root/session、closed run、unsafe filename、overwrite 冲突返回 1。 |
| 版本发布 | `scripts/bump-version.py {patch,minor,major}` | bump → 改写多源 → post-bump build 校验 | 旧版本 → 新版本同步到 pyproject/init/bundle.json | 源不一致抛 `VersionMismatchError`；post-bump build 失败抛 `PostBumpCommandError`。 |

## 边界与协议

| 模块 | 入站端口 | 出站端口 | 适配器 | 协议/数据 |
|------|----------|----------|--------|-----------|
| CLI/runtime | `python -m ai_quant_toolkit`、Python import、`aiqt-pol` | stdout/stderr、exit code、本地 `python_path` | argparse、Path | 命令参数、JSON/text。 |
| 计算 primitive | Python import、`primitives list` | pandas/dict/list、schema JSON | pandas/numpy | Series/DataFrame、metric dict、MCP-style schema。 |
| Artifact | `artifact` 子命令、session cursor | `.aiqt` state/manifest/events/files | filesystem、hashlib、jsonl | state.json、manifest.json、events.jsonl、sha256。 |
| data | `data` 子命令、provider class 调用 | CSV、metadata JSON、SDK/API 调用、credentials/cache 文件 | local-file、akshare、tushare、mootdx | OHLCV `date,symbol,open,high,low,close,volume,amount`。 |
| installer | install/uninstall 命令 | Claude CLI、本地 Codex/Claude 文件 | `claude` subprocess、filesystem | bundle manifest、agent TOML、plugin marketplace JSON、AIQT_MANAGED。 |
| plugins | 人工编辑 skill/agent/hook/plugin manifest | 构建脚本读取源目录 | 文件系统 | Markdown、JSON、plain text。 |
| build/release | `scripts/build-bundles.py`、`scripts/bump-version.py` | generated bundles、同步副本、版本源 | pathlib/shutil/json/re/subprocess | bundle.json、vertical-skills.json、skills.txt、version sources。 |

## 资源调度与故障恢复

| 系统资源 | 使用位置 | 原因 | 调度/控制方式 | 风险与收敛 |
|----------|----------|------|---------------|------------|
| 进程/调用栈 | CLI、primitive、installer、build、bump | 所有主流程同步执行 | argparse dispatch；函数 return/exit code | 长 provider/subprocess/build call 会阻塞当前进程；probe 对 endpoint 加 timeout。 |
| 线程 | `data/_probe.py:_run_endpoint` | 限制单 endpoint 探测等待 | `ThreadPoolExecutor(max_workers=1)`、5s timeout、`cancel_futures=True` | SDK 内部不可立即中止时线程可能短暂残留；总预算 15s 收敛。 |
| 磁盘 | `AIQT_HOME`、Codex/Claude 目录、fetch output、artifact、generated bundles | 保存 runtime、credential、cache、bundle、结果和 evidence | mkdir/write/replace/append；credential/cache chmod 0600 | 输出存在时拒绝覆盖；Codex unmanaged 目录拒绝删除；artifact closed run 拒绝写入；build 会重建 generated dirs。 |
| 网络 | akshare/tushare/mootdx provider 和 probe | 拉取 live OHLCV/健康状态 | fetch 无统一超时；probe 有 timeout | live API 失败包装为结构化 error/fallback。 |
| CPU/内存 | pandas/numpy primitive、OHLCV concat、tree hash、sha256 | 批量 DataFrame 计算、完整性校验 | 同步批处理，无流式/分页 | 大数据集可能占内存；MVP 只硬化日线 OHLCV。 |
| 子进程 | Claude installer、bump post-bump build | 调外部 `claude`/build 命令 | 顺序执行；失败即停 | 命令缺失/失败返回错误和重试命令。 |

## 缺少文档的聚类/模块

- 无。`src/ai_quant_toolkit` 主要行为聚类与 `plugins/`、`scripts/` 已分别由五个模块文档覆盖；`__pycache__`、`.egg-info`、生成缓存不纳入架构文档。
- `docs/product-management/` 与 `docs/superpowers/` 不属于代码架构，未计入本总览。

## 统计

- **模块数**: 5 个架构文档 + 1 个总览。
- **文件数**: `src/ai_quant_toolkit` 下 42 个 Python 文件，不含 `__pycache__`；`plugins/` 下 vertical 3 + agent 2 个 plugin；`scripts/` 下 2 个工具脚本。
- **语言/技术**: Python 3.11、pandas、numpy、argparse、importlib.resources、pytest；可选 akshare/tushare/mootdx/pyarrow。
- **测试/脚本/资产**: tests 覆盖 CLI、data、installer、registry、statistics、factors、backtest、artifacts、scripts、validation；live provider integration 默认由 pytest marker 排除。

## 待确认

- 无。
