# Plugins 模块架构

## 概要

`plugins/` 是 AIQT agent/skill 插件源目录，负责声明可安装插件的能力边界、agent 协作协议和 skill 真源。模块主线是扩展点驱动的声明装配，加上构建脚本的调用驱动同步：vertical skill 真源经 `scripts/build-bundles.py` 校验、复制到 agent plugin 和 package bundle；agent controller 通过 Executor/Reviewer/PASS 状态门控发布。模块边界是 Markdown/JSON/plain-text manifest 和 AIQT CLI/primitives 指针；资源风险集中在构建期目录重建、hash 校验、installer 用户目录写入和 live provider fallback。当前没有真实 hook 调度，hooks 为空预留，且构建脚本不复制 hooks。

## 目录树

```text
plugins/
├── vertical-plugins/
│   ├── data-source/
│   │   ├── .claude-plugin/plugin.json
│   │   ├── skills.txt
│   │   └── skills/data-access/
│   │       ├── SKILL.md
│   │       └── assets/
│   │           ├── provider-selection.md
│   │           ├── fallback-policy.md
│   │           ├── local-file.md
│   │           ├── akshare.md
│   │           ├── tushare.md
│   │           └── mootdx.md
│   ├── signal-research/
│   │   ├── .claude-plugin/plugin.json
│   │   ├── hooks/hooks.json
│   │   ├── skills.txt
│   │   └── skills/
│   │       ├── signal-research/SKILL.md
│   │       ├── factor-research/SKILL.md
│   │       └── quant-statistics/SKILL.md
│   └── strategy-research/
│       ├── .claude-plugin/plugin.json
│       ├── hooks/hooks.json
│       ├── skills.txt
│       └── skills/
│           ├── strategy-generate/SKILL.md
│           └── backtest-diagnose/SKILL.md
└── agent-plugins/
    ├── signal-researcher/
    │   ├── .claude-plugin/plugin.json
    │   ├── agents/signal-researcher.md
    │   └── skills/
    │       ├── data-access/
    │       ├── factor-research/
    │       ├── quant-statistics/
    │       └── signal-research/
    └── strategy-builder/
        ├── .claude-plugin/plugin.json
        ├── agents/strategy-builder.md
        └── skills/
            ├── backtest-diagnose/
            ├── data-access/
            ├── quant-statistics/
            └── strategy-generate/
```

## 功能聚类

| 聚类 | 核心实体/状态迁移/协作触发点 | 边界/协议 | 资源调度/故障恢复 |
|---|---|---|---|
| Vertical skill 真源 | skill 目录是声明和资产真源；`skills.txt` 可筛选进入 vertical bundle 的 skill；同名 skill 出现在多个 vertical 下时构建失败。触发点是构建读取 `vertical-plugins/*/skills/*`。 | Markdown front matter、`SKILL.md`、assets、plain text `skills.txt`。 | 构建期 hash 全目录；缺失 `skills.txt` 条目、symlink、非普通文件、同名冲突都 fail-fast。 |
| Agent controller 协议 | `signal-researcher.md` 与 `strategy-builder.md` 都声明 Stage Executor/Reviewer 循环：收集上下文、派发 executor、交 reviewer、返工，Reviewer PASS 后发布。触发点是 agent 收到用户请求。 | Agent Markdown，技能 manifest section `## Skills this agent uses`，禁止输出边界。 | Controller 不调度线程/队列；靠状态门禁收敛。Reviewer issues 回 executor，PASS 才 publish。 |
| Agent skill 同步副本 | `agent-plugins/*/skills` 是由 vertical skill 复制出的副本；技能集合由 agent md 反引号声明决定。触发点是构建脚本写 staging。 | 目录副本、Markdown skill、assets。 | `reset_dir(staging)` 后复制，hash 验证通过后替换 `skills`；禁止直接编辑副本。 |
| Data access research guide | `data-access` 规定 local file 优先、doctor 优先、probe 仅在 live status 重要时运行；失败后读 stdout JSON 和 fallback_options。触发点是研究任务需要行情数据。 | AIQT CLI：`data doctor --json`、`data doctor --json --probe`、`data fetch ohlcv ...`；provider 参考 assets。 | live provider 网络不稳定时显式 fallback；每个请求最多三 provider；不改变 universe/date/interval/adjust，不用 synthetic data 做证据。 |
| Signal/factor/statistics primitives guide | `signal-research`、`factor-research`、`quant-statistics` 只指向 AIQT primitives，并声明工程化 stage 输出由 agent plugin 审核。触发点是信号验证或因子证据需求。 | `python -m ai_quant_toolkit env python`、`primitives list --json`、`doctor`；Python import primitives。 | Runtime fail 进入 doctor；输出必须引用 metrics/artifacts。 |
| Strategy/backtest guide | `strategy-generate` 指向 backtest/statistics primitives；`backtest-diagnose` 指向 costs/diagnostics/metrics；fragile backtest 可作为 stopped output。触发点是策略生成或诊断需求。 | AIQT primitives、task-specific backtest scripts、logs、metrics、attachments。 | strategy-builder 要求保存脚本并提交 reviewer；失败/脆弱结果可停止，避免伪装成可发布。 |

## 架构图

```mermaid
flowchart LR
    subgraph Source[plugins source]
        VS[vertical-plugins<br/>skill SSOT]
        AP[agent-plugins<br/>controller protocol]
        ST[skills.txt]
        MF[agent skill manifest section]
    end

    subgraph Build[scripts/build-bundles.py]
        IDX[build_vertical_index<br/>tree_hash + conflict check]
        PRE[preflight<br/>manifest + missing skill check]
        SYNC[write_agent_bundle<br/>staging sync]
        VWR[write_vertical_bundle]
    end

    subgraph Package[src/ai_quant_toolkit/bundles]
        AB[agent bundle<br/>agents + skills + bundle.json]
        VB[vertical bundle<br/>skills + bundle.json]
    end

    subgraph Runtime[installed/runtime use]
        CTRL[stage controller<br/>Executor/Reviewer/PASS]
        CLI[AIQT CLI/primitives]
        INST[Claude/Codex installers]
    end

    VS --> IDX
    ST --> VWR
    AP --> PRE
    MF --> PRE
    IDX --> PRE
    PRE --> SYNC
    PRE --> VWR
    SYNC --> AB
    VWR --> VB
    AB --> INST
    VB --> INST
    AP --> CTRL
    VS --> CLI
```

## 模块协作

### 总纲

- 主驱动：构建脚本把源目录声明转成 package bundles；agent controller 把用户任务转成 Executor/Reviewer 循环。
- 执行形态：构建期同步文件，运行期由 agent/skill 文档引导调用 AIQT CLI/primitives。
- 扩展机制：新增 skill 真源、更新 `skills.txt`、更新 agent `## Skills this agent uses`。
- 状态载体：skill 目录 hash、manifest skill 列表、staging 目录、bundle manifest、Reviewer PASS/issues、provider fallback_options。
- 协议输出：`bundle.json`、agent/skill Markdown、Claude marketplace plugin、Codex agent TOML/skills。
- 非目标：不承载 Python primitive 实现、不做 hooks 调度、不生成投资建议/交易指令。

### 主导模型

| 模型 | 适用路径 | 说明 |
|---|---|---|
| 扩展点驱动 | `skills.txt`、agent skill manifest、skill assets | bundle 组合由声明控制；host/build 脚本按扩展点装配。 |
| 调用驱动 | `scripts/build-bundles.py`、AIQT CLI runtime 命令、installer 函数 | 命令/函数同步执行，结果是生成文件或错误码。 |
| 状态驱动 | Executor/Reviewer PASS、provider fallback、managed marker | 状态值决定 publish/retry/stop/fallback/拒绝覆盖。 |

### 分析轴

| 模型 | 触发 | 所有权 | 传递 | 时序 | 反馈 |
|---|---|---|---|---|---|
| 扩展点驱动 | 构建读取 `skills.txt` 或 agent md manifest section | vertical bundle 或 agent bundle | skill 名、Markdown skill、assets | 构建时同步 | bundle manifest、复制出的 skill、缺失 skill 错误 |
| 调用驱动 | 用户/CI 执行构建、安装或 AIQT CLI | 脚本、installer、CLI 子命令 | root、bundle、scope、provider、symbol/date/input/output 参数 | 同步执行 | return code、生成目录/JSON/CSV、stdout/stderr |
| 状态驱动 | reviewer 返回 PASS/issues，provider fetch 失败，installer 检查 marker | controller 协议、provider fallback policy、managed target | PASS、issues、fallback_options、managed marker | 命令后判断或审核循环 | 发布、返工、停止、fallback、跳过 unmanaged target |

### 辅助机制

- Markdown front matter 只提供 name/description 元数据；能力边界由正文规则和 agent 协议补足。
- Provider assets 辅助 data-access 判断，不直接调 provider。
- `hooks/hooks.json` 当前为空，不形成事件驱动或调度驱动；构建脚本当前不复制 hooks，启用前需更新 `scripts/build-bundles.py`。
- `tree_hash`、post-sync hash、managed marker 是保护机制，不是主业务流。

## 核心实体

| 实体 | 含义 | 存在理由 | 运行时物化 | 持久化/输出落点 | 生命周期 |
|---|---|---|---|---|---|
| `vertical-plugins/*/skills/*` | skill 真源目录 | 避免 agent 副本分叉 | 构建脚本读目录并计算 hash | package bundle skills、agent skill 副本 | 人工编辑后构建同步。 |
| `skills.txt` | vertical bundle skill 清单 | 允许 vertical bundle 显式选择技能和跨 vertical 引用共享 skill | `read_skills_txt()` 返回技能 tuple | `bundle.json.skills` | 缺失时回退扫描本 vertical 下所有 skill。 |
| Agent manifest section | `## Skills this agent uses` 下的反引号 skill 名 | 声明 agent bundle 可用技能 | `parse_manifest_file()` 用正则抽取 | agent bundle skills、`skill_sources` | 为空/缺失 section 构建失败。 |
| `SkillSource` | skill 名、所属 vertical、路径、tree hash | 建立唯一真源索引 | dataclass 实例 | 只在构建内存中存在 | 构建结束释放。 |
| `AgentManifest` | agent bundle 名、plugin dir、技能列表、警告 | 驱动 agent bundle 写入 | dataclass 实例 | `bundle.json` | 构建结束释放。 |
| `bundle.json` | 可安装 bundle manifest | installer 需要 agents/skills/plugin_name/kind/version | `load_bundle()` 读取 package resource | `src/ai_quant_toolkit/bundles/<bundle>/bundle.json` | 每次 build 重建。 |
| Stage controller | signal/strategy agent 协议 | 保证 Executor 产物经 Reviewer PASS 后发布 | Claude/Codex agent 文档加载 | stage 输出、artifacts | 每个用户任务一轮或多轮审核。 |
| Data provider fallback options | provider 失败后的候选恢复路径 | 防止静默换数据口径 | AIQT CLI stdout JSON | stage output 记录 provider attempts/errors/limitations | 每个数据请求最多三 provider。 |

## 状态迁移与协作触发点

| 实体/流程 | 状态载体/决策点 | 前值/条件 | 控制流入口/协作触发点 | 后值/结果 | 副作用/外部可见影响 |
|---|---|---|---|---|---|
| Vertical skill 索引 | `by_name` 和 `tree_hash` | skill 目录存在 | `build_vertical_index()` 遍历 `vertical-plugins/*/skills/*` | 唯一 skill 进入 `selected`；多源同名 fail | 构建停止并输出 conflict error。 |
| Agent manifest 读取 | `raw_skills`、`saw_section` | agent plugin 有 `agents/*.md` | `read_agent_manifest()` 解析 heading | dedupe 后得到 `AgentManifest`；缺 section/空清单 fail | 构建停止并输出 manifest error。 |
| Agent skill 同步 | staging 目录和 post-copy hash | manifest skill 均在 vertical index | `write_agent_bundle()` | staging rename 到 `agent-plugins/*/skills`，bundle 写入 | 覆盖同步副本，生成 package agent bundle。 |
| Vertical bundle 写入 | `skills.txt` 或目录扫描结果 | vertical plugin 存在 | `write_vertical_bundle()` | 写 skills 和 `bundle.json` | 生成 package vertical bundle；不复制 commands。 |
| Signal Researcher stage | Reviewer 结论 | executor draft/artifacts 已生成 | agent controller 发 reviewer | PASS 则 publish；issues 则返工 | 用户只看到通过审核的 stage 输出。 |
| Strategy Builder stage | Reviewer 结论和 backtest artifacts | strategy/backtest scripts、logs、metrics 已保存 | agent controller 发 reviewer | PASS 则 publish；issues 则返工；脆弱 backtest 可 stopped | 输出脚本/日志/指标/诊断；避免发布脆弱结果。 |
| Data fetch | stdout JSON `fallback_options` | provider fetch 失败 | `data-access` 规则要求检查 stdout JSON | 选择下一个 provider、停止或询问 scope change | 记录 provider attempts/errors/limitations；最多三 provider。 |
| Codex install | managed marker | target absent 或 AIQT-managed | `installer/codex.py install()` | 写 skills dir 和 agent TOML；unmanaged target fail/skip | 用户目录配置变化。 |

## 边界与协议

| 模块 | Inbound ports | Outbound ports | Adapters | Protocol/data |
|---|---|---|---|---|
| Plugin source | 人工编辑 skill/agent/hook/plugin manifest | 构建脚本读取源目录 | 文件系统 | Markdown、JSON、plain text。 |
| Bundle builder | `--root`、源目录 | `src/ai_quant_toolkit/bundles`、agent skills 副本 | Python `pathlib`/`shutil`/`json` | `bundle.json` schema：bundle/kind/plugin_name/skill_sources/agents/skills/version。 |
| Agent controllers | 用户任务、artifacts、Executor draft | Reviewer issues、PASS 后发布 | Claude/Codex agent runtime | Markdown stage protocol。 |
| AIQT runtime primitives | skill 中的 `python -m ai_quant_toolkit ...` 命令 | metrics、OHLCV、diagnostics、doctor output | AIQT CLI/Python imports | JSON stdout、CSV/Parquet、Python primitives。 |
| Installers | package bundles、bundle name、scope | Claude marketplace 或 Codex config | `installer/claude.py`、`installer/codex.py` | `.claude-plugin/plugin.json`、marketplace JSON、TOML、managed marker。 |

## 资源调度

| 系统资源 | 使用位置 | 原因 | 调度/控制 | 风险/收敛 |
|---|---|---|---|---|
| 磁盘 | `agent-plugins/*/skills`、`src/ai_quant_toolkit/bundles` | 构建同步和 package resource 生成 | 先 reset/staging，再 copy/rename | 会覆盖同步副本；按 AGENTS 只能改 vertical 真源。 |
| CPU | `tree_hash()` | 检测冲突和复制一致性 | 顺序 hash 每个 skill 文件 | 大 skill 目录会增加构建耗时；当前规模小。 |
| 进程/子进程 | Claude installer | 调外部 `claude` 命令 | add/update/install 顺序执行 | 命令缺失/失败返回错误和重试命令。 |
| 用户 home | Codex/Claude install 目标 | 安装 agent 和 skills | marker 防护 | unmanaged 目标不覆盖，避免破坏用户配置。 |
| 网络 | data provider probe/fetch | live 市场数据 | doctor 非 probe 优先，probe 按需，最多三 provider | 网络/API 失败走显式 fallback，不静默换口径。 |
| Python 解释器/import | runtime skill 指向 primitives | 保证使用 AIQT 环境 | `python -m ai_quant_toolkit env python` | import/runtime fail 后运行 `doctor`。 |

## 故障恢复

| 故障 | 检测点 | 恢复/收敛 |
|---|---|---|
| 同名 vertical skill 冲突 | `build_vertical_index()` | 构建失败；保留唯一 skill 真源后重跑。 |
| agent manifest 缺 section 或为空 | `read_agent_manifest()` | 补 `## Skills this agent uses` 和反引号 skill 名。 |
| `skills.txt` 指向不存在 skill | `write_vertical_bundle()` | 修正清单或新增 skill 真源。 |
| skill 目录含 symlink/非普通文件 | `tree_hash()` | 移除不支持路径，保持可复制文件树。 |
| post-sync hash mismatch | `write_agent_bundle()` | 构建失败；检查复制目标和源目录。 |
| Claude 命令不可用/失败 | `installer/claude.py` | 输出 marketplace 路径和 retry 命令。 |
| Codex 目标非 AIQT-managed | `installer/codex.py` | 拒绝覆盖或 uninstall 时跳过。 |
| live provider 失败 | `data-access` fallback policy | 检查 stdout JSON，按 fallback_options 选 provider；不改 universe/date/adjust。 |
| backtest 脆弱或失败 | `backtest-diagnose` skill | 输出 stopped result，可不发布。 |

## 依赖

- 构建依赖：Python 3.11+、标准库 `argparse/json/pathlib/shutil/hashlib/re`。
- 包版本依赖：`scripts/build-bundles.py` 从 `src/ai_quant_toolkit/__init__.py` 读取 `__version__`。
- 运行提示依赖：AIQT CLI、`ai_quant_toolkit.factors`、`ai_quant_toolkit.statistics`、`ai_quant_toolkit.backtest`。
- 数据 provider 可选依赖：`akshare`、`tushare`、`mootdx`、`pyarrow`。
- 安装适配依赖：Claude CLI、Codex user/project paths、managed marker。

## 测试与缺口

- 已覆盖：`tests/scripts/test_build_bundles.py` 验证 agent skill 同步、agent bundle manifest、vertical bundle 无 agents/commands、`skills.txt` 过滤和 assets 复制、同名冲突、缺失 skill。
- 已覆盖安装侧：`tests/installer/test_claude.py`、`tests/installer/test_bundles.py`、Codex/doctor 相关测试覆盖 bundle load 和 installer 失败路径。
- 缺口：`plugins/vertical-plugins/*/hooks/hooks.json` 为空，且 `scripts/build-bundles.py` 当前不复制 hooks；hooks 启用前需补构建逻辑和复制/安装测试。

## 待确认

- hooks 是否未来需要进入 generated bundle；当前构建脚本不复制 hooks。
