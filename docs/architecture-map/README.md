# AI Quant Toolkit `src` 架构总览

## 概要

- **范围**: `src/ai_quant_toolkit/` Python 包，含 CLI 入口、数据访问、安装器、研究 primitive、打包 bundle 资源和 artifact run/call evidence store。
- **主责**: 给 Claude Code/Codex 插件技能提供可安装 bundle、运行时发现、数据获取诊断和可复用量化计算 primitive；不实现交易工作站、agent loop、MCP server、数据仓库或完整回测引擎。
- **主导模型**: CLI 和安装器以同步调用驱动为主；数据访问以调用驱动 + 显式 provider 适配为主；bundle 资源是扩展点驱动的静态安装输入。
- **关键边界**: 入站为 `python -m ai_quant_toolkit ...` 和 Python import；出站为本地文件、平台 CLI、可选数据 SDK/API、JSON/CSV/Markdown 输出。
- **风险/缺口**: `src/ai_quant_toolkit/bundles/` 是生成资源，技能内容真源在 `plugins/vertical-plugins`；live provider 状态只在 `data doctor --probe` 时探测；artifact store 是本地文件协议，无跨进程锁。

## 目录树

```text
src/ai_quant_toolkit/
├── __main__.py                  # `python -m ai_quant_toolkit` 入口
├── _cli.py                      # 顶层 argparse、install/uninstall/data/artifact/doctor/env/primitives 分发
├── _doctor.py                   # Python、依赖、平台安装状态诊断
├── _registry.py                 # primitive 注册表与 docstring 暴露
├── data/                        # OHLCV 数据 CLI、provider、credential、probe、标准化
├── installer/                   # Claude/Codex 安装器、bundle 加载、AIQT_MANAGED marker
├── statistics/                  # 收益、回撤、绩效指标 primitive
├── factors/                     # IC、分组收益、泄露检查 primitive
├── backtest/                    # 成本和回测诊断 primitive
├── artifacts/                   # artifact run/call store、events、summary、兼容 writer
└── bundles/                     # 打包到 wheel 的 agent/vertical bundle 资源
```

## 功能聚类总览

| 聚类 | 核心实体、状态迁移、协作触发点 | 边界、协议 | 资源调度、故障恢复 |
|------|----------------------------|------------|--------------------|
| CLI 与运行时发现 | `main()` 解析 argv 后调用 `args.func`；`install` 写入 `~/.aiqt/python_path`；`env python` 读取该路径或回退 `sys.executable`；`artifact` 挂载 run/call evidence 命令。 | 入站 `python -m ai_quant_toolkit`；输出 stdout/stderr JSON 或文本、本地 `.aiqt` evidence。 | 单进程同步执行；导入失败、缺少 `--platform/--bundle`、未知平台、artifact root/session 缺失返回非零码。 |
| 数据访问 | `DataResult`、`DataProviderError`、`normalize_ohlcv()`、provider client；`cmd_fetch_ohlcv` 从 symbol/input 到 CSV + metadata。 | 入站 `data sources/doctor/credentials/fetch ohlcv`；出站本地 CSV/metadata、provider SDK/API。 | provider 逐 symbol 同步调用；局部失败可返回 partial exit 2；probe 有 5s endpoint timeout 和 15s 总预算。 |
| 安装与平台适配 | `Bundle`、`ManagedMarker`、Claude marketplace、Codex agent TOML/skills dir。 | 入站 install/uninstall；出站 `claude plugin ...` subprocess、本地 platform 文件。 | 先验证 importable；Codex 只删 AIQT-managed 目录；Claude 命令失败时输出重试命令和 marketplace 路径。 |
| 研究 primitive | 统计、因子、回测诊断函数；`REGISTRY` 暴露 importable primitive 清单。 | 入站 Python import 或 `primitives list`；输出 pandas 对象、dict/list。 | 纯函数同步计算；空输入、无有效样本、非法参数返回零值或抛 `ValueError`。 |
| Bundle 与 artifact | `bundle.json`、agent/skill Markdown、`ArtifactStore`、run/call manifest、events、summary、兼容 `write_text_artifact()`。 | bundle 是 wheel package data；artifact store 写 project-local `.aiqt`。 | bundle 通过 `importlib.resources` 读取；artifact safe slug/filename、默认拒绝覆盖、closed run 拒绝写入。 |

```mermaid
graph TB
  User["用户/宿主 agent"] --> CLI["__main__ / _cli"]
  CLI --> Doctor["_doctor"]
  CLI --> DataCLI["data/_cli"]
  CLI --> Installer["installer"]
  CLI --> Registry["_registry"]
  DataCLI --> Providers["local-file / akshare / tushare / mootdx"]
  Providers --> Normalize["normalize_ohlcv"]
  Installer --> Bundles["bundles package resources"]
  Installer --> Platforms["Claude marketplace / Codex files"]
  Registry --> Primitives["statistics / factors / backtest"]
  CLI --> Artifacts["artifacts CLI / ArtifactStore"]
  Primitives --> Artifacts
```

## 模块协作

### 总纲

- **主模型**: 调用驱动；CLI 明确选择命令函数、provider、安装平台和 bundle。
- **执行形态**: 单进程同步执行；只有 provider probe 用短生命周期线程池包住 endpoint 调用。
- **扩展机制**: bundle 资源安装到宿主平台后成为 agent/skill 扩展点；Python 包本身不运行扩展调度器。
- **状态承载**: `AIQT_HOME` 下的 `python_path`、`credentials.json`、`cache/provider_health.json`，平台安装目录的 `AIQT_MANAGED` marker，以及 project-local `.aiqt` run/call state。
- **协议输出**: stdout/stderr、JSON payload、CSV、metadata JSON、Markdown skill/agent 文件、本地 artifact state/manifest/events/files。
- **非主模型**: 不是事件总线、消息队列、后台 scheduler、自动 provider router 或交易执行系统。

### 主导模型

| 主导模型 | 适用路径 | 证据锚点 | 为什么是主导 |
|----------|----------|----------|--------------|
| 调用驱动 | 顶层 CLI、data CLI、doctor、primitive registry | `src/ai_quant_toolkit/_cli.py:build_parser/main`、`data/_cli.py:cmd_fetch_ohlcv`、`_registry.py:REGISTRY` | caller 通过命令和参数选择目标函数；函数 return/exit code 决定下一步。 |
| 扩展点驱动 | Claude/Codex bundle 安装 | `installer/claude.py:generate_marketplace/install`、`installer/codex.py:render_agent_toml/install`、`bundles/*/bundle.json` | 安装器把静态资源放到宿主平台约定目录；宿主后续加载 agent/skill。 |
| 数据驱动 | OHLCV 标准化与研究 primitive | `data/normalization.py:normalize_ohlcv`、`statistics/*`、`factors/*` | DataFrame/Series 到达后沿固定处理函数转换，输出继续作为研究输入。 |
| 状态驱动 | artifact run/call 写入 | `artifacts/_store.py:close_run/reopen_run/_ensure_writable_run` | run/call 状态决定写入、关闭、重开是否允许。 |

### 分析轴

| 主导模型 | 触发 | 所有权 | 传递 | 时序 | 反馈 |
|----------|------|--------|------|------|------|
| 调用驱动 | CLI caller 或 Python caller | 显式子命令/函数名/provider 名 | argparse namespace、函数参数 | 同步 | return int、异常、stdout/stderr、数据对象 |
| 扩展点驱动 | `install` caller 和宿主平台加载 | 平台 marketplace、agent TOML、skills 目录 | bundle resources、manifest、marker | 安装同步；加载由宿主决定 | 平台文件、subprocess return code |
| 数据驱动 | 数据读取或 provider 返回 | 固定下游 normalizer/primitive | DataFrame/Series/dict | 同步批处理 | 标准 DataFrame、summary dict、CSV/metadata |
| 状态驱动 | artifact state change | `.aiqt` shared state | state/manifest JSON | 同步读改写 | 新状态、event、拒绝写入错误 |

### 辅助机制

| 辅助机制 | 作用 | 证据锚点 | 不是主导模型的原因 |
|----------|------|----------|--------------------|
| `DataProviderError.fallback_options` | 把失败原因和候选 fallback 交给 LLM/用户判断。 | `data/types.py:DataProviderError`、provider `fetch_ohlcv` | 不自动推进下一 provider；只承载建议。 |
| `AIQT_MANAGED` marker | 保护安装器只覆盖/删除 AIQT 管理目录。 | `installer/markers.py`、`installer/codex.py` | 是安全约束，不决定业务流程。 |
| `data doctor` probe cache | 保存 provider endpoint 探测结果。 | `data/_probe.py:data_doctor_status/run_probe` | 默认 doctor 只读 cache；cache stale 只影响状态展示。 |
| artifact session cursor | 让 Codex/Claude session 省略 `--run-id` 写当前 run。 | `artifacts/_store.py:resolve_run_id` | 只定位当前 run，不决定数据或研究语义。 |

## 模块文档索引

| 模块/聚类 | 文档 | 语言/技术 | 说明 |
|-----------|------|-----------|------|
| CLI 与运行时 | [runtime-cli.md](runtime-cli.md) | Python argparse/stdout JSON | 顶层命令、data/artifact/doctor/env/primitives、运行时 registry。 |
| 数据访问 | [data-access.md](data-access.md) | Python pandas、optional SDK | OHLCV 标准化、provider、credential、probe、fetch CLI。 |
| 安装器 | [installer.md](installer.md) | Python importlib.resources、subprocess、filesystem | Claude/Codex 平台安装、bundle 加载、marker 安全。 |
| 研究 primitive | [research-primitives.md](research-primitives.md) | Python pandas/numpy | statistics/factors/backtest 纯函数和 registry。 |
| Bundle 与 artifact | [bundles-artifacts.md](bundles-artifacts.md) | Markdown/JSON package data、filesystem | 打包 agent/skill 资源和 `.aiqt` run/call evidence store。 |

## 跨聚类流程

| 流程 | 协作触发点 | 跨聚类路径 | 状态变化 | 失败/恢复 |
|------|----------|------------|----------|-----------|
| 安装 bundle | `python -m ai_quant_toolkit install ...` | CLI -> onboarding -> installer -> bundles -> platform files/CLI | 未安装 -> platform 文件/marketplace 存在；`python_path` 写入 | import 失败返回 1；Claude CLI 缺失/失败输出重试命令；Codex unmanaged 目标抛错。 |
| 获取 OHLCV | `data fetch ohlcv` | CLI -> data CLI -> provider -> normalizer -> output writer | symbols 未处理 -> successes/errors -> CSV + metadata 或 JSON 错误 | 无 symbol、输出存在、provider 全失败返回 1；部分成功返回 2 并写 partial metadata。 |
| provider 诊断 | `data doctor [--probe]` | data CLI -> probe/cache -> credentials/package checks | cache 缺失/旧值 -> status JSON；probe 写 cache | endpoint 超时/异常记录到 `probe_errors`；默认不刷新网络状态。 |
| primitive 发现 | `primitives list` | CLI -> registry -> import module -> inspect docstring | registry entry -> dict rows | import/docstring 缺失由测试覆盖；运行时异常会中断列表生成。 |
| artifact evidence 写入 | `artifact run/call/agent ...` | CLI -> artifact root resolver -> ArtifactStore -> `.aiqt/runs` | run/call in_progress -> manifest/files/events/summary 或 closed/stopped | 缺 root/session、closed run、unsafe filename、overwrite 冲突返回 1。 |

## 边界与协议

| 模块 | 入站端口 | 出站端口 | 适配器 | 协议/数据 |
|------|----------|----------|--------|-----------|
| CLI/runtime | `python -m ai_quant_toolkit`、Python import | stdout/stderr、exit code、本地 `python_path` | argparse、Path | 命令参数、JSON/text。 |
| data | `data` 子命令、provider class 调用 | CSV、metadata JSON、SDK/API 调用、credentials/cache 文件 | local-file、akshare、tushare、mootdx | OHLCV `date,symbol,open,high,low,close,volume,amount`。 |
| installer | install/uninstall 命令 | Claude CLI、本地 Codex/Claude 文件 | `claude` subprocess、filesystem | bundle manifest、agent TOML、plugin marketplace JSON、AIQT_MANAGED。 |
| primitives | Python import、registry | pandas/dict/list | pandas/numpy | Series/DataFrame、metric dict。 |
| bundles/artifacts | installer resource read、artifact CLI/write call | package resources、artifact files | importlib.resources、Path、ArtifactStore | Markdown/JSON/TOML、state.json、manifest.json、events.jsonl、text ref dict。 |

## 资源调度与故障恢复

| 系统资源 | 使用位置 | 原因 | 调度/控制方式 | 风险与收敛 |
|----------|----------|------|---------------|------------|
| 进程/调用栈 | CLI、primitive、installer | 所有主流程同步执行 | argparse dispatch；函数 return/exit code | 长 provider call 会阻塞当前进程；probe 对 endpoint 加 timeout。 |
| 线程 | `data/_probe.py:_run_endpoint` | 限制单 endpoint 探测等待 | `ThreadPoolExecutor(max_workers=1)`、5s timeout、shutdown cancel | SDK 内部不可立即中止时线程可能短暂残留；总预算 15s 收敛。 |
| 磁盘 | `AIQT_HOME`、Codex/Claude 目录、fetch output、artifact | 保存 runtime、credential、cache、bundle、结果和 evidence | mkdir/write/replace/append；credential/cache chmod 0600 | 输出存在时拒绝覆盖；Codex unmanaged 目录拒绝删除；artifact closed run 拒绝写入。 |
| 网络 | akshare/tushare/mootdx provider 和 probe | 拉取 live OHLCV/健康状态 | fetch 无统一超时；probe 有 timeout | live API 失败包装为结构化 error/fallback。 |
| CPU/内存 | pandas/numpy primitive、OHLCV concat | 批量 DataFrame 计算 | 同步批处理，无流式/分页 | 大数据集可能占内存；MVP 只硬化日线 OHLCV。 |

## 缺少文档的聚类/模块

- 无。`src` 下主要行为聚类已覆盖；`__pycache__`、`.egg-info`、生成缓存不纳入架构文档。
- `plugins.md` 描述 repo-root `plugins/` 源目录，不属于本次 `src` 目标范围，未计入本总览统计。

## 统计

- **模块数**: 5 个 `src` 架构文档 + 1 个总览。
- **文件数**: `src/ai_quant_toolkit` 下 42 个 Python 文件，不含 `__pycache__`；`src` 同时包含 Markdown/JSON bundle package data。
- **语言/技术**: Python 3.11、pandas、numpy、argparse、importlib.resources、pytest；可选 akshare/tushare/mootdx/pyarrow。
- **测试/脚本/资产**: tests 覆盖 CLI、data、installer、registry、statistics、factors、backtest、artifacts；live provider integration 默认由 pytest marker 排除。

## 待确认

- 无。
