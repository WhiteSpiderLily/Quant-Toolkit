# 计算 Primitive Core 架构

## 概要

- **范围**: `src/ai_quant_toolkit/statistics/`、`factors/`、`backtest/`、`_registry.py`、`_primitive_schemas.py`，以及 `_cli.py` 中的 `primitives list` 适配入口。
- **主责**: 提供轻量、可 import、确定性的量化研究计算 primitive——收益/回撤/绩效汇总、因子 IC/分组/泄露检查、成本敏感性和回测诊断；并通过 registry + schema 暴露稳定的 LLM-facing 契约。
- **主导模型**: 数据驱动；pandas Series/DataFrame 或数值参数进入纯函数，返回 Series/DataFrame/dict/list。Primitive 函数本身无文件/网络副作用。
- **关键边界**: 入站 Python import 或 `primitives list`；出站内存对象和 docstring/schema 描述。Stage evidence 落盘由 skill `Artifact Protocol` 和 artifact CLI 处理，不在本模块内。
- **风险/缺口**: 不是回测引擎，不生成交易信号、组合权重或投资建议；`diagnose_backtest` 是启发式检查；`__init__.py` 不重导出函数，调用者必须用全路径 import。

## 目录树

```text
src/ai_quant_toolkit/
├── _cli.py                  # primitives list CLI adapter（cmd_primitives）
├── _registry.py             # REGISTRY: 14 个 PrimitiveEntry + docstring 查询
├── _primitive_schemas.py    # PRIMITIVE_SCHEMAS: MCP-style input/output 契约 SSOT
├── statistics/
│   ├── returns.py           # simple_returns / forward_returns / cumulative_returns
│   ├── drawdown.py          # drawdown_series / max_drawdown
│   └── metrics.py           # performance_summary + 内部 annualized/sharpe/sortino helper
├── factors/
│   ├── ic.py                # compute_ic_series / ic_summary
│   ├── quantiles.py         # quantile_returns
│   └── leakage.py           # detect_future_return_factor_name / lookahead_perturbation_check
└── backtest/
    ├── costs.py             # turnover_cost / cost_sensitivity
    └── diagnostics.py       # diagnose_backtest
```

## 功能聚类

| 聚类 | 核心实体、状态迁移、协作触发点 | 边界、协议 | 资源调度、故障恢复 |
|------|----------------------------|------------|--------------------|
| 绩效统计 | `returns`/`drawdown`/`metrics` 计算 simple/forward/cumulative returns、drawdown series、max drawdown、Sharpe、Sortino、Calmar。 | pandas Series → float/dict/Series。 | 同步向量化；空输入/零分母返回 0。 |
| 因子评估 | `compute_ic_series`/`ic_summary`/`quantile_returns`/leakage check。 | factor/returns DataFrame、factor function callback。 | 同步批处理；样本不足跳过该日期或返回空 Series。 |
| 回测诊断 | `turnover_cost`/`cost_sensitivity`/`diagnose_backtest`。 | 数值参数 → float/list/dict。 | 同步纯计算；高换手/缺成本/交易数不足/跑输 benchmark 合成 flags + severity。 |
| Primitive 注册与契约 | `_registry.REGISTRY` 定义 14 个公开 primitive 身份；`_primitive_schemas.PRIMITIVE_SCHEMAS` 定义其 LLM-facing input/output 契约；`annualized_return`/`sharpe_ratio`/`sortino_ratio` 是 `performance_summary` 内部 helper，不单独进 registry。 | registry row → `{module,name,description}`；schema dict → input/output 契约。 | `validate_primitive_schemas()` 校验 registry 身份、必填字段、描述、签名、必选参数、默认值而不包装运行时调用；`primitives list` 保持轻量 `{name,module,description}` 发现。 |

## 架构图

```mermaid
graph TD
  Registry["_registry.REGISTRY"] --> Stats["statistics primitives"]
  Registry --> Factors["factors primitives"]
  Registry --> Backtest["backtest primitives"]
  Schemas["_primitive_schemas.PRIMITIVE_SCHEMAS"] --> Validate["validate_primitive_schemas()"]
  Validate --> Registry
  CLI["_cli.cmd_primitives"] --> Registry
  Stats --> Metrics["performance_summary"]
  Factors --> IC["compute_ic_series / ic_summary"]
  Factors --> Leakage["lookahead_perturbation_check"]
  Backtest --> Diagnose["diagnose_backtest"]
  Caller["Python caller / primitives list"] --> Registry
  Caller --> Stats
  Caller --> Factors
  Caller --> Backtest
  BuildScript["scripts/build-bundles.py"] --> Schemas
  BuildScript --> AssetsSkill["vertical assets/primitives.json"]
```

## 模块协作

### 总纲

- **主驱动**: 数据驱动；DataFrame/Series/数值参数沿固定计算路径转换为结果。
- **执行形态**: 同步纯函数；无内部调度器、无 IO。
- **扩展机制**: `_registry.REGISTRY` 手动列出公开 primitive；`_primitive_schemas.PRIMITIVE_SCHEMAS` 定义 schema 契约；`validate_primitive_schemas()` 校验一致性；无动态插件扫描；`statistics/__init__.py`、`factors/__init__.py`、`backtest/__init__.py` 不重导出函数。
- **状态承载**: 函数参数、pandas 中间对象、返回 dict/list/Series/DataFrame。
- **协议输出**: Python 内存对象；`primitives list` 输出 14 条 docstring JSON/text；构建脚本从 schema 生成 `assets/primitives.json`。
- **非主模型**: 不是策略引擎、交易执行器或工作流 orchestrator。

### 主导模型

| 主导模型 | 适用路径 | 证据锚点 | 为什么是主导 |
|----------|----------|----------|--------------|
| 数据驱动 | statistics/factors/backtest 函数 | `statistics/*.py`、`factors/*.py`、`backtest/*.py` | 输入数据/参数沿固定计算路径转换为结果。 |
| 调用驱动 | primitive list 与 schema 查询 | `_cli.py:cmd_primitives`、`_registry.py:primitive_description/primitives_as_dicts` | CLI caller 请求 registry rows，逐条 import 和 inspect。 |

### 分析轴

| 主导模型 | 触发 | 所有权 | 传递 | 时序 | 反馈 |
|----------|------|--------|------|------|------|
| 数据驱动 | DataFrame/Series/数值参数到达函数 | 固定函数下游 | data item、函数参数 | 同步批处理 | Series/DataFrame/dict/list/float |
| 调用驱动 | `primitives list` 或 direct import | 函数名/module path | registry entry | 同步 | row dict、call result |

### 辅助机制

| 辅助机制 | 作用 | 证据锚点 | 不是主导模型的原因 |
|----------|----------|----------|--------------------|
| `factor_func` callback | leakage perturbation 对用户因子函数做 before/after 比较。 | `factors/leakage.py:lookahead_perturbation_check` | callback 是被测对象，不调度全局流程。 |
| docstring inspection | 暴露 primitive 描述给 LLM。 | `_registry.py:primitive_description` | 只生成说明，不改变计算路径。 |
| pandas index/column intersection | 对齐 factor 和 returns。 | `factors/ic.py`、`factors/quantiles.py` | 数据准备 helper，不独立驱动。 |
| artifact 写入协议 | skill 运行后保存 metrics/code/logs/summary。 | `plugins/vertical-plugins/*/skills/*/SKILL.md`、`artifacts/_cli.py` | evidence handoff 发生在 skill/agent 边界；primitive 函数不写 artifact。 |

## 核心实体

| 实体 | 含义 | 存在理由 | 运行时物化 | 持久化/输出落点 | 生命周期 |
|------|------|----------|------------|-----------------|----------|
| equity/returns Series | 绩效统计输入。 | 计算收益、回撤、risk-adjusted metrics。 | pandas Series。 | 函数返回值或 caller 内存。 | caller 创建，函数内转换/dropna。 |
| factor/returns panel | 因子横截面评估输入。 | 计算 rank IC 和分组收益。 | pandas DataFrame。 | Series/DataFrame 返回。 | caller 提供，函数按日期/标的对齐。 |
| leakage perturbation panel | 泄露检测输入与修改副本。 | 观察未来数据扰动是否影响过去输出。 | baseline/corrupted DataFrame。 | result dict。 | 函数内 copy 后丢弃。 |
| backtest diagnosis dict | 回测风险 flag 输出。 | 标记高换手、缺成本、交易数不足、跑输 benchmark。 | dict。 | caller 内存/报告。 | 每次调用重建。 |
| `REGISTRY` | primitive 公开目录。 | CLI 和 agent 可发现计算函数。 | 14 个 `PrimitiveEntry`。 | stdout rows。 | import 时创建，人工维护。 |
| `PRIMITIVE_SCHEMAS` | primitive LLM-facing schema 定义。 | 为每个 primitive 定义 input/output 契约、必填参数、默认值。 | 14 个 schema dict。 | `validate_primitive_schemas()` 校验；构建脚本生成 `assets/primitives.json`。 | Python 包 SSOT；构建脚本从 schema 生成垂直资产，不可手工维护。 |
| `cmd_primitives` | registry 到 CLI 输出的适配函数。 | 让 agent 通过 `python -m ai_quant_toolkit primitives list` 做轻量发现。 | argparse handler。 | stdout JSON/text。 | 每次 CLI 调用同步 import registry 条目。 |

## 状态迁移与协作触发点

| 实体/流程 | 状态载体/决策点 | 前值/条件 | 控制流入口/协作触发点 | 后值/结果 | 副作用/外部可见影响 |
|-----------|-----------------|---------------|----------|---------------|------------------------|
| `forward_returns` | `periods` | `periods <= 0` | direct function call | 抛 `ValueError` | 无 |
| `performance_summary` | equity values | empty 或首值为 0 | direct function call | 零值 summary 或 metrics dict | 无 |
| `compute_ic_series` | common dates/symbols、valid count | 无交集或有效样本低于 `min_valid` | direct function call | empty/filtered IC Series | 无 |
| `quantile_returns` | shared sample count | `len(shared) < n_groups` | direct function call | 跳过该日期 | 无 |
| leakage check | `passed` | future perturb 后 past output 变化与否 | direct function call + callback | `passed` bool 和 before/after 值 | 无 |
| backtest diagnosis | `flags` | turnover/cost/trade/benchmark 条件 | direct function call | flags + severity | 无 |
| primitive discovery | registry row import/docstring | `REGISTRY` 条目存在 | `primitives list` CLI 或 `primitives_as_dicts()` | `{name,module,description}` rows | stdout JSON/text；无 artifact 写入 |
| schema 校验 | registry × schemas | 构建或测试时调用 | `validate_primitive_schemas()` | 错误清单或通过 | 构建失败或测试失败；不写 artifact |

```mermaid
stateDiagram-v2
  [*] --> InputData
  InputData --> Validated
  Validated --> EmptyOrZero: insufficient/empty/zero denominator
  Validated --> Computed: valid data
  Computed --> Result
  EmptyOrZero --> Result
  Result --> [*]
```

## 边界与协议

| 模块 | 入站端口 | 出站端口 | 适配器 | 协议/数据 |
|------|----------|----------|--------|-----------|
| `statistics` | Python function call | float/Series/dict | pandas/numpy | equity/returns Series。 |
| `factors` | Python function call | Series/DataFrame/dict | pandas | factor/returns panels、callback。 |
| `backtest` | Python function call | float/list/dict | 无 | numeric assumptions。 |
| `_registry` | CLI/Python call | row dicts | importlib/inspect | module/name/docstring。 |
| `_primitive_schemas` | Python call | schema dicts | `validate_primitive_schemas()` | primitive identity/input/output 契约。 |
| `_cli.cmd_primitives` | `python -m ai_quant_toolkit primitives list [--json]` | stdout text/JSON | argparse | registry rows。 |

## 资源调度

| 系统资源 | 使用位置 | 原因 | 调度/控制方式 | 风险与收敛 |
|----------|----------|------|---------------|------------|
| CPU | pandas/numpy vector math | 计算指标和因子统计 | 同步函数调用 | 大 panel 计算耗时；无并行。 |
| 内存 | DataFrame copies/ranks/qcut | 对齐、rank、扰动副本 | 函数局部对象 | large panel 占内存；调用结束释放引用。 |
| 调用栈 | primitive direct calls | 函数式 API | caller 控制 | 异常直接给 caller。 |
| stdout | `cmd_primitives` | 输出 primitive 清单 | JSON/text 同步打印 | registry import/docstring 异常会中断命令；测试覆盖 importability/docstring。 |

## 故障恢复

| 故障 | 恢复动作 | 终止原因/输出 |
|------|----------|---------------|
| 空输入/无样本 | 返回空 Series/DataFrame 或零值 summary | caller 可继续报告证据不足。 |
| 非法 `periods`/`n_groups` | 抛 `ValueError` | 输入不满足函数契约。 |
| downside/std 为 0 或 NaN | 返回 0.0 ratio | 避免除零/NaN 输出。 |
| 过少交易/缺成本/高换手 | 添加 flags，severity 升级 | 诊断 dict。 |
| registry 条目不可 import 或无 docstring | `primitives_as_dicts()`/测试 | 运行时会中断 list；`tests/test_registry.py` 提前发现。 |
| schema 与 registry 不一致 | `validate_primitive_schemas()` 返回错误清单 | 构建脚本 fail-fast；`tests/test_primitive_schemas.py` 提前发现。 |

## 依赖

| 方向 | 依赖 | 说明 |
|------|------|------|
| 上游 | agent skills、用户脚本、`primitives list` | 调用 primitive 或查询清单。 |
| 下游 | pandas、numpy | 核心数值和表格计算。 |
| 构建期 | `scripts/build-bundles.py` | 从 `_primitive_schemas.py` 生成 vertical skill `assets/primitives.json`。 |
| 外部 | 无网络/文件依赖 | primitive 本身无 IO。 |

## 测试与缺口

- `tests/statistics/` 覆盖 returns 和 performance summary。
- `tests/factors/` 覆盖 IC、quantile returns、leakage name/perturbation。
- `tests/backtest/` 覆盖 turnover/cost sensitivity/backtest diagnosis。
- `tests/test_registry.py` 覆盖 registry 条目 importable/callable/docstring 和 row schema；`python -m ai_quant_toolkit primitives list --json` 当前输出 14 条。
- `tests/test_primitive_schemas.py` 覆盖 schema 校验一致性。
- 缺口：primitive 不覆盖完整回测、投资建议、策略生成——这是产品非目标。`annualized_return`、`sharpe_ratio`、`sortino_ratio` 有间接覆盖，但不是 registry 公开入口。

## 待确认

- 无。
