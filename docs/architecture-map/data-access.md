# 数据访问架构图

## 概要

- **范围**: `src/ai_quant_toolkit/data/`，含数据 CLI、OHLCV 标准化、provider、credential、provider health probe 和 symbol helper；并覆盖 `plugins/vertical-plugins/data-source/skills/data-access/` 对数据访问的 agent-facing 协议。
- **主责**: 为 agent/用户提供日线 OHLCV 获取、标准 schema、结构化 provider 错误、provider 状态诊断和 Tushare credential 管理；data-access skill 只规定 provider 选择、fallback 和 evidence 落盘规则。
- **主导模型**: 调用驱动 + 数据驱动；CLI 显式调用 provider，provider raw output 固定流入 `normalize_ohlcv()`。
- **关键边界**: 入站 `python -m ai_quant_toolkit data ...` 和 data-access skill 指令；出站 CSV、metadata JSON、`AIQT_HOME` credential/cache、可选 provider SDK/API、artifact CLI evidence。
- **风险/缺口**: 不做自动静默 provider fallback；fetch 无统一网络 timeout；只硬化 daily OHLCV，非分钟/tick/基本面。

## 目录树

```text
src/ai_quant_toolkit/data/
├── _cli.py                  # data 子命令：sources/doctor/credentials/fetch ohlcv
├── _credentials.py          # AIQT_HOME credentials.json 读写，Tushare token
├── _probe.py                # provider installed/configured/working 状态与 probe cache
├── normalization.py         # OHLCV 标准列和 normalize_ohlcv()
├── symbols.py               # symbol upper、A-share/ETF-like 判定
├── types.py                 # DataResult、DataProviderError
├── akshare_client.py        # 兼容导出 AkshareClient/DataResult
└── providers/
    ├── local_file.py        # CSV/parquet 本地输入适配
    ├── akshare.py           # AKShare stock/ETF 适配
    ├── tushare.py           # Tushare daily 适配，需 token
    └── mootdx.py            # Mootdx get_k_data 适配

plugins/vertical-plugins/data-source/skills/data-access/
├── SKILL.md                 # provider 选择、fallback、artifact protocol
└── assets/                  # provider-selection/fallback/local-file/akshare/tushare/mootdx 规则
```

## 功能聚类

| 聚类 | 核心实体、状态迁移、协作触发点 | 边界、协议 | 资源调度、故障恢复 |
|------|----------------------------|------------|--------------------|
| OHLCV fetch CLI | `cmd_fetch_ohlcv` 校验 interval/output/symbols，逐 symbol 调 `fetch_one_provider`，汇总 successes/errors。 | CLI args；stdout JSON；CSV + `.metadata.json`。 | 同步批处理；全失败 exit 1，部分成功 exit 2，输出存在且未 overwrite exit 1。 |
| 标准化 | `normalize_ohlcv` 统一列名、日期、数值列、排序和缺失 optional warning。 | provider raw DataFrame -> 标准 DataFrame + warnings。 | pandas 批处理；缺必填列抛 `ValueError`，provider 包装为结构化 error。 |
| Provider 适配 | `LocalFileProvider`、`AkshareClient`、`TushareProvider`、`MootdxProvider`。 | 本地 CSV/parquet；akshare/tushare/mootdx SDK。 | 延迟 import 可选依赖；provider 失败转 `DataProviderError` + fallback_options。 |
| Credential | `write_tushare_token/read_tushare_token/clear_tushare_token`。 | `AIQT_HOME/credentials.json`、`TUSHARE_TOKEN` env、one-shot token。 | 写临时 `.partial.json` 后 replace，chmod 0600。 |
| Health probe | `data_doctor_status/run_probe`、probe cache。 | `AIQT_HOME/cache/provider_health.json`；stdout JSON/text。 | 默认只读本地状态；`--probe` 用线程池 endpoint timeout；cache 文件 chmod 0600。 |
| Agent-facing data skill | `data-access` skill 要求 local-file 优先、doctor 优先、最多三 provider、禁止 synthetic data，并写 artifact call/summary。 | Markdown skill + assets -> AIQT data CLI + artifact CLI。 | skill 不直接调 provider SDK；fallback 不改变 universe/date/interval/adjust；缺 session/root 时先创建 artifact run。 |

## 架构图

```mermaid
graph TD
  DataCLI["data/_cli.py"] --> Sources["cmd_sources"]
  DataCLI --> Doctor["cmd_data_doctor"]
  DataCLI --> Creds["cmd_credentials_*"]
  DataCLI --> Fetch["cmd_fetch_ohlcv"]
  Fetch --> Select["fetch_one_provider"]
  Select --> Local["LocalFileProvider"]
  Select --> Akshare["AkshareClient"]
  Select --> Tushare["TushareProvider"]
  Select --> Mootdx["MootdxProvider"]
  Local --> Normalize["normalize_ohlcv"]
  Akshare --> Normalize
  Tushare --> Normalize
  Mootdx --> Normalize
  Normalize --> Result["DataResult"]
  Doctor --> Probe["data_doctor_status / run_probe"]
  Creds --> CredentialFile["AIQT_HOME/credentials.json"]
  Probe --> Cache["AIQT_HOME/cache/provider_health.json"]
  Skill["data-access SKILL.md"] --> DataCLI
  Skill --> ArtifactCLI["artifact CLI"]
```

## 模块协作

### 总纲

- **主模型**: 调用驱动；data CLI 不自动 route/fallback，provider 由参数指定。
- **执行形态**: 单进程同步 fetch；probe endpoint 通过局部线程池加 timeout。
- **扩展机制**: provider class 是适配器族，不是动态 plugin registry。
- **状态承载**: `DataResult.metadata`、`DataProviderError`、credentials/cache 文件、CLI successes/errors 列表、skill artifact call/summary。
- **协议输出**: 标准 OHLCV DataFrame、CSV、metadata JSON、provider status JSON、artifact evidence 路径。
- **非主模型**: 不是数据仓库，不维护全局 symbol master，不做静默 fallback。

### 主导模型

| 主导模型 | 适用路径 | 证据锚点 | 为什么是主导 |
|----------|----------|----------|--------------|
| 调用驱动 | `data fetch ohlcv` provider 调用 | `data/_cli.py:cmd_fetch_ohlcv/fetch_one_provider` | CLI 参数指定 provider，每个 symbol 同步调用目标 provider。 |
| 数据驱动 | provider raw output 到标准 OHLCV | `data/normalization.py:normalize_ohlcv` | DataFrame 进入固定标准化路径后输出标准 schema。 |
| 调用驱动 | `data doctor --probe` endpoint 探测 | `data/_probe.py:run_probe/_run_endpoint` | `--probe` 显式触发 endpoint 函数执行并写 cache。 |

### 分析轴

| 主导模型 | 触发 | 所有权 | 传递 | 时序 | 反馈 |
|----------|------|--------|------|------|------|
| 调用驱动 | CLI caller | provider 参数和子命令 | argparse Namespace、symbol/date/adjust | 同步逐 symbol | `DataResult`、`DataProviderError`、exit code |
| 数据驱动 | provider 返回 raw DataFrame | 固定 normalizer | DataFrame + symbol/date_col | 同步批处理 | 标准 DataFrame + warnings |
| 调用驱动 | `data doctor --probe` | provider endpoint 函数表 | zero-arg probe function | 同步循环 + endpoint timeout | cache dict、probe_errors |

### 辅助机制

| 辅助机制 | 作用 | 证据锚点 | 不是主导模型的原因 |
|----------|------|----------|--------------------|
| `fallback_options` | 告知可尝试 provider。 | `data/types.py`、provider error blocks | CLI 不自动消费，只输出给调用者。 |
| `column_overrides()` | local-file 自定义列名映射。 | `data/_cli.py:column_overrides` | 只是输入转换 helper。 |
| `symbol` helpers | ETF/A-share 识别和 upper。 | `data/symbols.py` | 只影响 provider 参数，不独立推进流程。 |
| probe cache stale 标记 | 展示旧探测状态是否过期。 | `data/_probe.py:_cache_stale` | stale 不触发自动刷新。 |
| Artifact Protocol | data-access skill 生成证据时写 artifact call、artifacts/code/logs 和 agent summary。 | `plugins/vertical-plugins/data-source/skills/data-access/SKILL.md` | 证据落盘辅助研究输出；不驱动 provider fetch。 |

## 核心实体

| 实体 | 含义 | 存在原因 | 运行时物化 | 持久化/输出落点 | 生命周期说明 |
|------|------|----------|------------|-----------------|--------------|
| `DataResult` | provider 成功返回的数据和 metadata。 | 统一 provider 成功协议。 | frozen dataclass。 | CLI stdout metadata、output metadata file。 | provider fetch 创建，caller 消费。 |
| `DataProviderError` | provider 失败的机器可读异常。 | 让 agent/用户看到失败类型和 fallback。 | frozen dataclass Exception。 | stdout JSON error。 | provider 抛出，CLI 捕获或上游处理。 |
| 标准 OHLCV DataFrame | `date,symbol,open,high,low,close,volume,amount`。 | 隔离 provider raw schema。 | pandas DataFrame。 | CSV output 或 caller 内存。 | normalizer 创建，排序/dropna 后返回。 |
| Tushare credential | token 配置状态。 | Tushare 需要 token，但安装不强制依赖包存在。 | dict/str。 | `$AIQT_HOME/credentials.json`、env fallback。 | set/clear/status/fetch 读取。 |
| provider health cache | endpoint working 状态。 | 避免默认 doctor 发网络请求。 | dict。 | `$AIQT_HOME/cache/provider_health.json`，chmod 0600。 | `--probe` 写，doctor 读并标记 stale。 |
| data-access skill | agent-facing 数据访问规则。 | 让 agent 按同一 provider/fallback/evidence 边界使用 `src/data`。 | Markdown + assets。 | vertical plugin 真源、generated bundle skill。 | 构建同步到 agent/vertical bundle，host agent 运行时读取。 |

## 状态迁移与协作触发点

| 实体/流程 | 状态载体/判定点 | 前置值/条件 | 控制流入口/触发点 | 后置值/结果 | 副作用/外部可见影响 |
|-----------|-----------------|---------------|----------|---------------|------------------------|
| fetch interval | `args.interval` | 非 `1d` | `cmd_fetch_ohlcv` | unsupported result | stdout JSON error，exit 1 |
| output overwrite | output path exists and not overwrite | 目标文件存在 | `cmd_fetch_ohlcv` | refused | stdout JSON error，exit 1 |
| symbol collection | `symbols` list | CLI symbol + symbols-file 可能为空 | `read_symbols` + `cmd_fetch_ohlcv` | list 非空或 missing | 空列表输出 error，exit 1 |
| provider success/failure | `successes/errors` lists | 每个 symbol 未处理 | `fetch_one_provider` 调用 | 成功追加 result 或失败追加 error | 全失败 exit 1；部分成功 exit 2 |
| output persistence | `output` path | 有至少一个 success 且指定 output | `cmd_fetch_ohlcv` | CSV + metadata 写入 | 文件系统可见；partial metadata 标记失败 symbol |
| credential write | credentials dict | token arg/input 存在 | `write_tushare_token` | `tushare` key 更新 | chmod 0600 credentials file |
| probe cache | cache dict | `--probe` 为 true | `run_probe` + `write_probe_cache` | providers working/errors 写入 | health cache 更新，文件权限设为 0600 |
| skill fallback decision | stdout JSON + `fallback_options` | provider fetch 失败 | data-access skill 规则要求检查输出 | 尝试下一个 provider、停止或询问 scope change | stage 输出记录 attempts/errors/limitations；artifact 可记录证据 |

```mermaid
stateDiagram-v2
  [*] --> ValidateArgs
  ValidateArgs --> Error: unsupported interval/output exists/no symbols
  ValidateArgs --> Fetching: valid args
  Fetching --> AllFailed: errors and no successes
  Fetching --> Partial: successes and errors
  Fetching --> Success: successes only
  Partial --> WriteOutput: output requested
  Success --> WriteOutput: output requested
  WriteOutput --> Done
  AllFailed --> Error
  Error --> [*]
  Done --> [*]
```

## 边界与协议

| 模块 | 入站端口 | 出站端口 | 适配器 | 协议/数据 |
|------|----------|----------|--------|-----------|
| `data/_cli.py` | `python -m ai_quant_toolkit data ...` | JSON/text、CSV、metadata JSON | argparse、Path | provider/status/fetch payload。 |
| provider classes | `fetch_ohlcv(...)` | DataResult/DataProviderError | local-file/akshare/tushare/mootdx | daily OHLCV。 |
| `_credentials.py` | credential commands/provider init | credentials file/env | filesystem、env | JSON token state，0600 权限。 |
| `_probe.py` | `data doctor` | provider status JSON/cache | importlib.util、SDK endpoint functions | installed/configured/working/last_probe。 |
| `data-access` skill | agent/host skill invocation | AIQT data CLI、artifact CLI | Markdown/assets | provider selection、fallback policy、artifact protocol。 |

## 资源调度

| 系统资源 | 使用位置 | 原因 | 调度/控制方式 | 风险与收敛 |
|----------|----------|------|---------------|------------|
| 网络 | akshare/tushare/mootdx fetch 和 probe | live 数据/健康检查 | fetch 同步调用；probe endpoint 5s timeout | fetch 无统一 timeout；失败包装为 error。 |
| 线程 | `_run_endpoint` | 避免单个 probe 无限等待 | `ThreadPoolExecutor(max_workers=1)`、`cancel_futures=True` | SDK 卡住时线程关闭不等；总预算限制继续探测。 |
| 磁盘 | local-file、output、credentials、cache | 输入/输出/状态持久化 | Path read/write/replace/chmod | output 防覆盖；credential 和 probe cache 设 0600；unsupported suffix 抛错。 |
| CPU/内存 | pandas normalize/concat | 合并 symbol 数据和类型转换 | 同步 DataFrame 操作 | 大量 symbol/行会占内存；MVP 未做 streaming。 |

## 故障恢复

| 故障 | 恢复动作 | 终止原因/输出 |
|------|----------|---------------|
| provider SDK/API 异常 | 包装 `DataProviderError`，带 `fallback_options` | JSON error 或 partial JSON。 |
| Tushare token 缺失 | 抛 `MissingCredential`，fallback 到 mootdx/akshare/local-file 建议 | fetch 失败 payload。 |
| Mootdx 不支持 adjust | 抛 `UnsupportedAdjust` | fetch 失败 payload。 |
| probe endpoint 超时/异常 | 记录 `probe_errors`，继续其他 endpoint/provider | cache/status 保留 partial 事实。 |
| local-file unsupported suffix | 抛 `ValueError` | caller/test 可见。 |

## 依赖

| 方向 | 依赖 | 说明 |
|------|------|------|
| 上游 | `_cli.py` 顶层 parser、agent skills | 挂载 data 命令并调用 helper。 |
| 上游 | data-access skill | 指导 agent 使用 data CLI 和 artifact CLI，不直接拥有 provider SDK。 |
| 下游 | pandas、akshare、tushare、mootdx、pyarrow | 数据读取、标准化、可选 provider。 |
| 外部 | 本地文件、provider 网络 API、`AIQT_HOME`、project `.aiqt` artifact root | 输入/输出、credential/cache、evidence。 |

## 测试与缺口

- `tests/test_data_cli.py` 覆盖 doctor、local-file fetch output/metadata、防覆盖、symbols-file、结构化失败、partial exit 2。
- `tests/data/` 覆盖 normalization、symbols、types、credentials、probe、local-file、akshare/tushare/mootdx provider。
- `tests/data/test_akshare_client_integration.py` 是 live integration，pytest 默认 `-m 'not integration'` 排除。
- `tests/scripts/test_build_bundles.py` 间接覆盖 data-access skill assets 复制到 generated bundles。
- 缺口：fetch live SDK call 无统一 timeout；非 daily OHLCV 明确非 MVP；Markdown skill 的 provider/fallback 规则主要靠文档约束，不由 `src/data` 运行时强制。

## 待确认

- 无。
