# 安装器架构图

## 概要

- **范围**: `src/ai_quant_toolkit/installer/` 与顶层 install/uninstall 调用路径。
- **主责**: 从 package resources 读取 agent/vertical bundle，安装/卸载到 Claude Code 或 Codex，并用 marker 避免覆盖非 AIQT 管理目标。
- **主导模型**: 调用驱动 + 扩展点驱动；CLI 显式选择平台和 bundle，安装器把资源放入宿主平台扩展点。
- **关键边界**: 入站 install/uninstall 参数；出站 Claude CLI subprocess、Codex per-role agent TOML/skills 目录、Claude marketplace 文件、`AIQT_MANAGED`。
- **风险/缺口**: Codex project scope 被硬禁用；Claude 依赖外部 `claude` 命令；vertical bundle 在 Codex 只安装 skills 不写 agent TOML；bundle 资源是生成产物，不是 skill 内容真源。

## 目录树

```text
src/ai_quant_toolkit/installer/
├── bundles.py       # Bundle dataclass、bundle.json 读取、bundle_root
├── claude.py        # marketplace 生成、claude plugin command 调用/卸载
├── codex.py         # Codex agent TOML/skills 目录安装和卸载
├── markers.py       # AIQT_MANAGED marker 读写与安全检查
├── onboarding.py    # 可选 Tushare token 交互/参数写入
└── _util.py         # importlib.resources Traversable -> Path copy
```

## 功能聚类

| 聚类 | 核心实体、状态迁移、协作触发点 | 边界、协议 | 资源调度、故障恢复 |
|------|----------------------------|------------|--------------------|
| Bundle 加载 | `Bundle`、`load_bundle()`、`bundle_root()` 读取 `bundles/<name>/bundle.json`，保留 `kind/agents/skills`。 | importlib.resources package data。 | 同步读取；未知 bundle 抛 `ValueError`。 |
| Claude 安装 | `generate_marketplace()` 复制全部 5 个 bundle 到 `$AIQT_HOME/marketplace`，写 marketplace/plugin manifest，再安装指定 plugin。Claude 保持 `agents/*.md` 中声明的命名角色 agent。 | 本地 marketplace、外部 `claude` CLI。 | 缺少 `claude` 返回 1；subprocess 失败输出 stderr 和重试命令。 |
| Codex 安装 | `install()` 写 `~/.agents/skills/aiqt-<bundle>` skills 目录；`kind=agent` 时为每个 `agents/*.md` 角色生成独立 `~/.codex/agents/aiqt-<role>.toml`，所有 role TOML 共享同一个 managed bundle skills 目录；install/update 时删除该 bundle 不再存在的 obsolete managed TOML。 | 本地 Codex/skills 文件。 | vertical bundle 不写 agent TOML；project scope 返回 1；unmanaged 目标抛 `FileExistsError`；卸载只删 managed。 |
| Marker 安全 | `ManagedMarker`、`AIQT_MANAGED`、`ensure_managed_or_absent()`。 | JSON marker 文件。 | marker 缺失/坏 JSON 视为 unmanaged，不覆盖不删除。 |
| Onboarding | `maybe_onboard_tushare()`。 | stdin/getpass/token arg、credentials file。 | `--no-input` 或非 tty 不提示；clear/replace/skip 分支。 |

## 架构图

```mermaid
graph TD
  CLI["cmd_install / cmd_uninstall"] --> Onboarding["maybe_onboard_tushare"]
  CLI --> Claude["installer/claude.py"]
  CLI --> Codex["installer/codex.py"]
  Claude --> BundleLoad["load_bundle / bundle_root"]
  Codex --> BundleLoad
  BundleLoad --> Resources["src/ai_quant_toolkit/bundles/*"]
  Claude --> Marketplace["AIQT_HOME/marketplace"]
  Claude --> ClaudeCLI["claude plugin commands"]
  Codex --> CodexFiles["~/.codex/agents + ~/.agents/skills"]
  Codex --> Marker["AIQT_MANAGED"]
  Onboarding --> Credentials["AIQT_HOME/credentials.json"]
```

## 模块协作

### 总纲

- **主模型**: 调用驱动；平台参数决定 Claude 或 Codex installer。
- **执行形态**: 同步文件复制/写入；Claude 路径同步执行 subprocess。
- **扩展机制**: 宿主平台 agent/skill/plugin marketplace 是扩展点；AIQT 安装器只投放资源。
- **状态承载**: `Bundle` manifest、`ManagedMarker`、平台文件、`AIQT_HOME/marketplace`。
- **协议输出**: return code、stderr/stdout、per-role agent TOML、plugin JSON、skills Markdown。
- **非主模型**: 不是远程 marketplace 发布器，不创建 virtualenv，不安装 Python 依赖。

### 主导模型

| 主导模型 | 适用路径 | 证据锚点 | 为什么是主导 |
|----------|----------|----------|--------------|
| 调用驱动 | CLI -> platform install/uninstall | `_cli.py:cmd_install/cmd_uninstall`、`installer/claude.py:install`、`installer/codex.py:install` | 参数决定目标平台和 bundle，函数同步执行。 |
| 扩展点驱动 | 平台资源投放 | `installer/claude.py:generate_marketplace`、`installer/codex.py:render_role_toml` | 资源写入宿主平台约定扩展点，后续由宿主加载。 |

### 分析轴

| 主导模型 | 触发 | 所有权 | 传递 | 时序 | 反馈 |
|----------|------|--------|------|------|------|
| 调用驱动 | install/uninstall 命令 | `platform`/`bundle` 显式目标 | bundle name、scope、dry_run、AIQT_HOME | 同步 | return code、stderr |
| 扩展点驱动 | installer 写资源 | Claude marketplace/Codex agent-skill path | package resources、manifest、marker | 安装同步；平台加载异步于 AIQT | 可见文件、平台安装状态 |

### 辅助机制

| 辅助机制 | 作用 | 证据锚点 | 不是主导模型的原因 |
|----------|------|----------|--------------------|
| `copy_resource_tree()` | 递归复制 package resources。 | `installer/_util.py` | 只是文件传输 helper。 |
| `AIQT_MANAGED` | 防止覆盖/删除用户文件。 | `installer/markers.py` | 安全判定，不推进安装目标选择。 |
| Tushare onboarding | 安装时可选写 token。 | `installer/onboarding.py` | 只补充 data provider 状态，不决定平台安装。 |

## 核心实体

| 实体 | 含义 | 存在原因 | 运行时物化 | 持久化/输出落点 | 生命周期说明 |
|------|------|----------|------------|-----------------|--------------|
| `Bundle` | installable bundle manifest。 | 安装器需知道 plugin name、kind、agents、skills、version。 | frozen dataclass。 | 来自 `bundles/*/bundle.json`；`kind` 为 `agent` 或 `vertical`。 | 每次 load 创建。 |
| `ManagedMarker` | AIQT 管理目录标识。 | 防误覆盖/误删。 | frozen dataclass。 | `AIQT_MANAGED` JSON。 | install 写，doctor/uninstall 读。 |
| Claude marketplace | 本地 plugin marketplace。 | Claude Code 安装本地 plugin 需要 marketplace。 | directory + plugin manifests。 | `$AIQT_HOME/marketplace`。 | Claude install 每次重建。 |
| Codex agent TOML | Codex agent 配置。 | 把 agent bundle 的每个命名角色注册给 Codex。 | text TOML。 | `~/.codex/agents/aiqt-<role>.toml`。 | 每个 `agents/*.md` 生成一个 role TOML，所有 role 共享同一 managed bundle skills 目录。install 时删除不再存在的 obsolete managed TOML；uninstall 删除该 bundle 的全部 managed TOML。 |
| Skills dir | Codex skill 资源目录。 | Codex skill path 需要本地文件；vertical bundle 只需要此目录。 | directory tree。 | `~/.agents/skills/aiqt-<bundle>`。 | install 重建 managed dir，uninstall 删除 managed dir。 |

## 状态迁移与协作触发点

| 实体/流程 | 状态载体/判定点 | 前置值/条件 | 控制流入口/触发点 | 后置值/结果 | 副作用/外部可见影响 |
|-----------|-----------------|---------------|----------|---------------|------------------------|
| bundle 加载 | manifest path | `bundle.json` 存在 | `load_bundle(bundle)` | `Bundle` dataclass | 无 |
| Claude marketplace | marketplace dir | 可能存在旧目录 | `generate_marketplace` | 旧目录删除，新 marketplace 写入 | `$AIQT_HOME/marketplace` 可见 |
| Claude command | subprocess returncode | `claude` 命令存在 | `claude.install` | 全部成功 return 0 或失败 returncode | stderr 输出失败命令/重试命令 |
| Codex skills dir | target dir marker | 不存在或 AIQT-managed | `codex.install` | 目录重建，marker 写入 | `~/.agents/skills/...` 可见 |
| Codex agent TOML | bundle kind + agents | `kind=agent` | `render_role_toml` | 每个 role 一个 agent TOML 写入 | `~/.codex/agents/aiqt-<role>.toml` 可见；obsolete managed TOML 被删除 |
| Codex vertical bundle | bundle kind | `kind=vertical` | `codex.install` | 跳过 agent TOML，仅 skills dir | 不创建 `.codex/agents` 文件 |
| Codex unmanaged 目标 | marker 判定 | 目标存在但非 managed | `ensure_managed_or_absent` | 抛 `FileExistsError` | 防止覆盖用户文件 |
| Project scope | `PROJECT_SCOPE_SUPPORTED` | scope 为 project | `codex.install` | return 1 | stderr 提示 user scope |

```mermaid
stateDiagram-v2
  [*] --> LoadBundle
  LoadBundle --> ClaudePath: platform=claude-code
  LoadBundle --> CodexPath: platform=codex
  ClaudePath --> MarketplaceGenerated
  MarketplaceGenerated --> ClaudeInstalled: commands success
  MarketplaceGenerated --> ClaudeFailed: command missing/fails
  CodexPath --> ManagedCheck
  ManagedCheck --> CodexInstalled: absent or managed
  CodexInstalled --> RoleTomls: kind=agent
  CodexInstalled --> SkillsOnly: kind=vertical
  RoleTomls --> StaleCleanup: remove obsolete managed TOMLs
  StaleCleanup --> [*]
  ManagedCheck --> CodexFailed: unmanaged or project scope
  ClaudeInstalled --> [*]
  SkillsOnly --> [*]
  ClaudeFailed --> [*]
  CodexFailed --> [*]
```

## 边界与协议

| 模块 | 入站端口 | 出站端口 | 适配器 | 协议/数据 |
|------|----------|----------|--------|-----------|
| `bundles.py` | bundle name | `Bundle`、resource root | importlib.resources | bundle.json schema。 |
| `claude.py` | install/uninstall call | marketplace files、`claude` subprocess | filesystem、subprocess | plugin.json、marketplace.json、CLI args。 |
| `codex.py` | install/uninstall call | skills dir；agent bundle 额外 per-role TOMLs | filesystem | per-role TOML text、skills config paths、AIQT marker。 |
| `markers.py` | directory path | marker dataclass/bool | JSON file | `AIQT_MANAGED` schema。 |

## 资源调度

| 系统资源 | 使用位置 | 原因 | 调度/控制方式 | 风险与收敛 |
|----------|----------|------|---------------|------------|
| 磁盘 | marketplace、Codex files、marker | 安装资源落地 | rmtree/mkdir/write/copy | unmanaged 目标拒绝；Claude marketplace 每次重建。 |
| 进程 | Claude subprocess | 调用宿主 CLI 安装插件 | 顺序执行 marketplace add/update/install | 命令失败即停止并输出重试命令。 |
| stdin | onboarding | 可选采集 Tushare token | tty + no_input 判断 | 非 tty 不阻塞安装。 |

## 故障恢复

| 故障 | 恢复动作 | 终止原因/输出 |
|------|----------|---------------|
| unknown bundle | `load_bundle` 抛 `ValueError` | 安装中断。 |
| Claude CLI 不存在 | marketplace 已生成，打印命令 | return 1。 |
| Claude subprocess 失败 | 打印 stderr、marketplace、全部重试命令 | return subprocess code。 |
| Codex project scope | 打印 unsupported | return 1。 |
| Codex unmanaged target | 抛 `FileExistsError` 或卸载时 WARN skip | 防止破坏用户文件。 |
| Codex vertical bundle uninstall | 只删除 managed skills dir | 无 agent TOML 可删。 |

## 依赖

| 方向 | 依赖 | 说明 |
|------|------|------|
| 上游 | `_cli.py:cmd_install/cmd_uninstall` | 参数校验、runtime registry、平台选择。 |
| 下游 | `data/_credentials.py` | onboarding 写 Tushare token。 |
| 外部 | Claude Code CLI、Codex config dirs、package data | 平台安装协议和资源来源。 |

## 测试与缺口

- `tests/installer/test_bundles.py` 覆盖 bundle manifest 读取。
- `tests/installer/test_claude.py` 覆盖 dry-run、缺少 CLI、subprocess 成功/失败、uninstall。
- `tests/installer/test_codex.py` 覆盖 agent bundle TOML、vertical bundle skills-only、project scope fail、managed uninstall。
- `tests/installer/test_markers.py` 覆盖 marker 读写和 missing marker。
- `tests/installer/test_onboarding.py` 覆盖 no-input、token arg、interactive skip。
- 缺口：Codex project scope 明确禁用；Claude 真实 CLI 行为依赖外部版本。

## 待确认

- 无。
