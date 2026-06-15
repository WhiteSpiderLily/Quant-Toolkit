# 运行时 CLI 与安装分发架构

## 概要

- **范围**: `src/ai_quant_toolkit/__main__.py`、`_cli.py`、`_doctor.py`、`_pol_cli.py`、`installer/`、`bundles/`（package data），以及 `scripts/bump-version.py` 发布工具链。`scripts/build-bundles.py` 的 plugin SSOT 同步在 [plugins.md](plugins.md) 描述。
- **主责**: 提供 `python -m ai_quant_toolkit` 命令入口与子命令分发；从 package resources 读取 bundle 并安装/卸载到 Claude Code 或 Codex；暴露运行时 Python 路径、primitive 清单、平台与依赖诊断；管理发布版本号同步。
- **主导模型**: 调用驱动 + 扩展点驱动；CLI 显式选择命令、平台、bundle；installer 把资源放入宿主平台扩展点。
- **关键边界**: 入站 argv、install/uninstall 参数；出站 stdout/stderr、exit code、`AIQT_HOME/python_path`、Claude CLI subprocess、Codex per-role agent TOML/skills 目录、`AIQT_MANAGED` marker、marketplace 文件。
- **风险/缺口**: 不提供 PATH-level `aiqt` console script；Codex project scope 硬禁用；Claude 依赖外部 `claude` 命令；bundle 资源是构建产物，不是 skill 内容真源；`aiqt-pol` 是 validation fixture 专用入口，依赖 editable repo。

## 目录树

```text
src/ai_quant_toolkit/
├── __main__.py             # `python -m ai_quant_toolkit` 入口，调 _cli.main()
├── _cli.py                 # 顶层 argparse、install/uninstall/data/artifact/doctor/env/primitives 分发
├── _doctor.py              # Python、依赖、runtime registry、平台 bundle 状态诊断
├── _pol_cli.py             # aiqt-pol: validation fixture harness 入口（pyproject script）
├── installer/
│   ├── _util.py            # importlib.resources Traversable → Path copy
│   ├── bundles.py          # Bundle dataclass、bundle.json 读取、bundle_root
│   ├── claude.py           # marketplace 生成、claude plugin 命令调用/卸载
│   ├── codex.py            # Codex agent TOML/skills 目录安装和卸载
│   ├── markers.py          # AIQT_MANAGED marker 读写与安全检查
│   └── onboarding.py       # 可选 Tushare token 交互/参数写入
└── bundles/                # package data: 7 个 bundle（agent + vertical），由 build-bundles.py 生成
    ├── signal-researcher/  # kind=agent: agents/*.md + skills/*
    ├── strategy-builder/   # kind=agent
    ├── portfolio-manager/  # kind=agent
    ├── signal-research/    # kind=vertical: skills/*
    ├── strategy-research/  # kind=vertical
    ├── portfolio-management/  # kind=vertical
    └── data-source/        # kind=vertical

scripts/
└── bump-version.py         # patch/minor/major 版本同步：pyproject、__init__、bundle.json、build 校验
```

## 功能聚类

| 聚类 | 核心实体、状态迁移、协作触发点 | 边界、协议 | 资源调度、故障恢复 |
|------|----------------------------|------------|--------------------|
| 命令分发 | `build_parser()` 创建子命令；`main()` parse 后调用 `args.func(args)`；`add_data_parser/add_artifact_parser` 挂载下游模块。 | argv → argparse Namespace → handler return int。 | 同步单进程；argparse 处理缺失子命令。 |
| 安装入口 | `cmd_install/cmd_uninstall` 校验 `platform/bundle`，先 `verify_importable()`，再 `maybe_onboard_tushare()`，延迟导入平台 installer。 | 入站 install/uninstall；出站 installer return code。 | importability 失败返回 1；未知平台返回 2；缺失 platform/bundle `SystemExit(1)`。 |
| 运行时发现 | `aiqt_home()`、`runtime_python()`、`write_runtime_registry()`。 | `AIQT_HOME` env 或 `~/.aiqt`；`python_path` 文本文件。 | install 时写当前 `sys.executable`；env 缺失时回退当前 Python；路径有效性由 doctor 判定，不静默修复。 |
| 诊断 | `cmd_doctor` 调 `_doctor.run()`，输出 Python、依赖（numpy/pandas/akshare/tushare/mootdx/pyarrow）、runtime registry、Claude/Codex 各 bundle 状态。 | stdout JSON/text；importlib.util、filesystem。 | 只读诊断；bundle stale 由版本比较判定。 |
| Primitive 发现 | `cmd_primitives` 调 `primitives_as_dicts()`；详见 [computation-core.md](computation-core.md)。 | stdout JSON/text。 | registry 动态 import；importability 由 tests 约束。 |
| Bundle 加载 | `Bundle` dataclass、`load_bundle()`、`bundle_root()` 读取 `bundles/<name>/bundle.json`，保留 `kind/agents/skills/plugin_name/version`。 | importlib.resources package data。 | 同步读取；未知 bundle 抛 `ValueError`。 |
| Claude 安装 | `generate_marketplace()` 复制全部 7 个 bundle 到 `$AIQT_HOME/marketplace`，写 marketplace/plugin manifest，再 subprocess 调 `claude plugin marketplace add/update/install`。 | 本地 marketplace、外部 `claude` CLI。 | 缺 `claude` 返回 1；subprocess 失败输出 stderr 和全部重试命令。 |
| Codex 安装 | `install()` 写 `~/.agents/skills/aiqt-<bundle>` skills 目录；`kind=agent` 时为每个 `agents/*.md` 角色生成独立 `~/.codex/agents/aiqt-<role>.toml`，所有 role TOML 共享同一 managed bundle skills 目录；install 时删除该 bundle 不再存在的 obsolete managed TOML。 | 本地 Codex/skills 文件。 | vertical bundle 不写 agent TOML；project scope 返回 1；unmanaged 目标抛 `FileExistsError`；卸载只删 managed。 |
| Marker 安全 | `ManagedMarker`、`AIQT_MANAGED`、`ensure_managed_or_absent()`。 | JSON marker 文件。 | marker 缺失/坏 JSON 视为 unmanaged，不覆盖不删除。 |
| Onboarding | `maybe_onboard_tushare()`。 | stdin/getpass/token arg、credentials file。 | `--no-input` 或非 tty 不提示；clear/replace/skip 分支。 |
| Validation fixture 入口 | `_pol_cli.py` 解析 editable repo 下 `docs/product-management/validation/fixtures/aiqt-pol-v0.1` 并转给 harness CLI。 | `aiqt-pol` pyproject script。 | 缺 fixture 返回 2；不依赖已安装 AIQT runtime。 |
| 版本发布 | `scripts/bump-version.py` patch/minor/major，同步 `pyproject.toml`、`__init__.py::__version__`、各 `bundle.json::version`，并校验 build。 | CLI argv + repo 文件。 | 版本不一致抛 `VersionMismatchError`；post-bump build 失败抛 `PostBumpCommandError`。 |

## 架构图

```mermaid
graph TD
  Main["__main__.py"] --> CLI["_cli.main"]
  CLI --> Parser["build_parser"]
  Parser --> Data["add_data_parser"]
  Parser --> Artifact["add_artifact_parser"]
  Parser --> Install["cmd_install / cmd_uninstall"]
  Parser --> Doctor["cmd_doctor"]
  Parser --> Env["cmd_env"]
  Parser --> Primitives["cmd_primitives"]
  Install --> Runtime["write_runtime_registry"]
  Install --> Onboarding["maybe_onboard_tushare"]
  Install --> Installer["installer.claude / installer.codex"]
  Installer --> BundleLoad["load_bundle / bundle_root"]
  BundleLoad --> Bundles["bundles package data"]
  Installer --> Claude["Claude marketplace + claude CLI"]
  Installer --> Codex["Codex agents/skills + marker"]
  Doctor --> DoctorMod["_doctor.run"]
  Primitives --> Registry["_registry.primitives_as_dicts"]
  PolCLI["_pol_cli.py"] --> Fixture["validation fixture harness"]
  Bump["scripts/bump-version.py"] --> Pyproject["pyproject.toml"]
  Bump --> InitVer["__init__.py __version__"]
  Bump --> BundleVer["bundles/*/bundle.json version"]
  Bump --> Build["post-bump build-bundles 校验"]
```

## 模块协作

### 总纲

- **主驱动**: 调用驱动；用户/CI 命令解析后同步调用目标 handler。
- **执行形态**: 同步 CLI handler + installer 文件复制；Claude 路径同步执行 subprocess；无后台任务。
- **扩展机制**: 下游模块通过 `add_*_parser()` 挂到同一 parser；新平台 installer 加 `if platform ==` 分支；新 bundle 加进 `BUNDLES` 元组与 marketplace 列表。
- **状态承载**: argparse Namespace、`AIQT_HOME/python_path`、`ManagedMarker`、平台文件、`AIQT_HOME/marketplace`、bundle `version` 字段。
- **协议输出**: return int、stdout/stderr、JSON/text、per-role agent TOML、plugin JSON、skills Markdown、`AIQT_MANAGED`。
- **非主模型**: 不是 command bus；不是远程 marketplace 发布器；不创建 virtualenv；不安装 Python 依赖；不解释 skill 内容。

### 主导模型

| 主导模型 | 适用路径 | 证据锚点 | 为什么是主导 |
|----------|----------|----------|--------------|
| 调用驱动 | 全部顶层命令、install/uninstall 平台选择、bundle load、bump-version | `_cli.py:build_parser/main/cmd_install`、`installer/claude.py:install`、`installer/codex.py:install`、`installer/bundles.py:load_bundle`、`scripts/bump-version.py:bump` | parser 显式设 `func`，`main()` 同步调用并转 int；平台/bundle 参数决定导入哪个 installer。 |
| 扩展点驱动 | 平台资源投放 | `installer/claude.py:generate_marketplace`、`installer/codex.py:render_role_toml`、`bundles/*/bundle.json` | installer 把资源投放到宿主平台约定扩展点，后续由宿主加载。 |

### 分析轴

| 主导模型 | 触发 | 所有权 | 传递 | 时序 | 反馈 |
|----------|------|--------|------|------|------|
| 调用驱动 | 用户/CI 执行 module command 或 bump-version | 子命令 handler / 平台 installer / 版本源 | argparse Namespace、bundle/scope、root、part | 同步 | exit code、stdout/stderr、生成文件/JSON/TOML |
| 扩展点驱动 | install 写资源 | Claude marketplace / Codex agent-skill path | package resources、manifest、marker | 安装同步；平台加载异步于 AIQT | 可见文件、平台安装状态 |

### 辅助机制

| 辅助机制 | 作用 | 证据锚点 | 不是主导模型的原因 |
|----------|----------|----------|--------------------|
| 延迟 import installer/provider | 避免未用平台/可选依赖影响其他命令。 | `_cli.py:cmd_install` | import 只服务调用目标，不选择流程。 |
| `require_option()` | 缺少 platform/bundle 时打印可选值并退出。 | `_cli.py:require_option` | 只是参数校验。 |
| `runtime_python()` | 给 skill/agent 找到安装 AIQT 的 Python。 | `_cli.py:runtime_python` | 只读路径，不调度工作。 |
| `copy_resource_tree()` | 递归复制 package resources。 | `installer/_util.py` | 只是文件传输 helper。 |
| `AIQT_MANAGED` | 防止覆盖/删除用户文件。 | `installer/markers.py` | 安全判定，不推进安装目标选择。 |
| Tushare onboarding | 安装时可选写 token。 | `installer/onboarding.py` | 只补充 data provider 状态，不决定平台安装。 |
| artifact session cursor | 让 Codex/Claude session 省略 `--run-id`。 | `artifacts/_store.py:resolve_run_id`（详见 [artifacts.md](artifacts.md)） | 只解析当前 run，不决定业务状态。 |
| package-data 配置 | 保证 Markdown/JSON/TOML 入 wheel。 | `pyproject.toml` | 打包声明，不是运行时协作。 |
| `_pol_cli.py` | validation fixture 专用入口。 | `_pol_cli.py:main` | 仅服务 PoL harness，不走 runtime registry。 |

## 核心实体

| 实体 | 含义 | 存在理由 | 运行时物化 | 持久化/输出落点 | 生命周期 |
|------|------|----------|------------|-----------------|----------|
| `argparse.ArgumentParser` | 顶层命令树。 | 统一所有用户入口。 | `build_parser()` 局部对象。 | 无；输出 help/error。 | 每次 CLI 调用创建一次。 |
| `AIQT_HOME/python_path` | 当前安装运行时 Python 记录。 | 已安装 skill 需知道哪个 Python 可 import AIQT。 | `Path` + 文本内容。 | `$AIQT_HOME/python_path`。 | install 覆盖写；env/doctor 读取。 |
| `Bundle` | installable bundle manifest。 | installer 需知道 plugin name、kind、agents、skills、version。 | frozen dataclass。 | `bundles/*/bundle.json`；`kind` ∈ {`agent`, `vertical`}。 | 每次 load 创建。 |
| `ManagedMarker` | AIQT 管理目录标识。 | 防误覆盖/误删。 | frozen dataclass。 | `AIQT_MANAGED` JSON。 | install 写，doctor/uninstall 读。 |
| Claude marketplace | 本地 plugin marketplace。 | Claude Code 安装本地 plugin 需要 marketplace。 | directory + plugin manifests。 | `$AIQT_HOME/marketplace`。 | Claude install 每次重建。 |
| Codex agent TOML | Codex agent 配置。 | 把 agent bundle 的每个命名角色注册给 Codex。 | text TOML。 | `~/.codex/agents/aiqt-<role>.toml`。 | 每个 `agents/*.md` 生成一个 role TOML，所有 role 共享同一 managed bundle skills 目录；install 时删 obsolete managed TOML；uninstall 删该 bundle 全部 managed TOML。 |
| Skills dir | Codex skill 资源目录。 | Codex skill path 需要本地文件；vertical bundle 只需此目录。 | directory tree。 | `~/.agents/skills/aiqt-<bundle>`。 | install 重建 managed dir，uninstall 删除 managed dir。 |
| doctor payload | 运行时、依赖、平台状态。 | 安装排障和 agent 运行前检查。 | dict。 | stdout JSON/text。 | 每次 doctor 调用重建。 |
| `BumpResult` | bump-version 执行结果。 | 报告改了哪些源、post-bump 命令是否成功。 | dataclass。 | stdout。 | 单次 bump 创建。 |

## 状态迁移与协作触发点

| 实体/流程 | 状态载体/判定点 | 前置值/条件 | 控制流入口/协作触发点 | 后置值/结果 | 副作用/外部可见影响 |
|-----------|-----------------|---------------|----------|---------------|------------------------|
| CLI dispatch | `args.func` | argv 可解析且子命令存在 | `main(argv)` 显式调用 | handler return 转 int | stdout/stderr、exit code |
| install 参数校验 | `platform/bundle` | 参数可能为空 | `cmd_install/cmd_uninstall` | 缺失时 `SystemExit(1)` | stderr 列出可选值 |
| runtime registry 写入 | `python_path` | AIQT importable，平台 installer 将执行 | `cmd_install` | 文件内容为 `sys.executable` | `$AIQT_HOME/python_path` 更新 |
| env 读取 | `runtime_python()` | `python_path` 存在或缺失 | `cmd_env` | 存在则返回文件内容，否则当前 Python | stdout 打印路径 |
| doctor valid 判定 | `Path(python).exists()` | runtime path 可能缺失/无效 | `_doctor.runtime_status` | `valid` bool | JSON/text 诊断输出 |
| bundle 加载 | manifest path | `bundle.json` 存在 | `load_bundle(bundle)` | `Bundle` dataclass | 无 |
| Claude marketplace | marketplace dir | 可能存在旧目录 | `generate_marketplace` | 旧目录删除，新 marketplace 写入 | `$AIQT_HOME/marketplace` 可见 |
| Claude command | subprocess returncode | `claude` 命令存在 | `claude.install` | 全部成功 return 0 或失败 returncode | stderr 输出失败命令/重试命令 |
| Codex skills dir | target dir marker | 不存在或 AIQT-managed | `codex.install` | 目录重建，marker 写入 | `~/.agents/skills/...` 可见 |
| Codex agent TOML | bundle kind + agents | `kind=agent` | `render_role_toml` | 每个 role 一个 agent TOML | `~/.codex/agents/aiqt-<role>.toml` 可见；obsolete managed TOML 被删 |
| Codex vertical bundle | bundle kind | `kind=vertical` | `codex.install` | 跳过 agent TOML，仅 skills dir | 不创建 `.codex/agents` 文件 |
| Codex unmanaged 目标 | marker 判定 | 目标存在但非 managed | `ensure_managed_or_absent` | 抛 `FileExistsError` | 防止覆盖用户文件 |
| Codex project scope | `PROJECT_SCOPE_SUPPORTED` | scope 为 project | `codex.install` | return 1 | stderr 提示 user scope |
| bump-version | `VERSION_SOURCES` 各文件 | 输入版本号格式合法 | `bump()` | 同步所有源到 next version | `VersionMismatchError` 当源不一致；post-bump build 失败抛 `PostBumpCommandError` |

```mermaid
stateDiagram-v2
  [*] --> Parsed: main parses argv
  Parsed --> InstallPath: install/uninstall
  Parsed --> ReadOnly: doctor/env/primitives
  Parsed --> Downstream: data/artifact subcommand
  InstallPath --> ClaudePath: platform=claude-code
  InstallPath --> CodexPath: platform=codex
  ClaudePath --> MarketplaceGenerated
  MarketplaceGenerated --> ClaudeInstalled: claude CLI ok
  MarketplaceGenerated --> ClaudeFailed: claude missing/fails
  CodexPath --> ManagedCheck
  ManagedCheck --> CodexInstalled: absent or managed
  ManagedCheck --> CodexFailed: unmanaged or project scope
  CodexInstalled --> RoleTomls: kind=agent
  CodexInstalled --> SkillsOnly: kind=vertical
  RoleTomls --> StaleCleanup
  ReadOnly --> [*]
  Downstream --> [*]
  ClaudeInstalled --> [*]
  SkillsOnly --> [*]
  StaleCleanup --> [*]
  ClaudeFailed --> [*]
  CodexFailed --> [*]
```

## 边界与协议

| 模块 | 入站端口 | 出站端口 | 适配器 | 协议/数据 |
|------|----------|----------|--------|-----------|
| `__main__/_cli` | module argv | stdout/stderr/exit code | argparse | command args、JSON/text |
| `_doctor` | `cmd_doctor` | stdout payload | importlib.util、filesystem | dependency bool、bundle status dict |
| `_pol_cli` | `aiqt-pol` script argv | harness stdout/exit | sys.path 注入 fixture root | harness CLI args |
| `installer/bundles.py` | bundle name | `Bundle`、resource root | importlib.resources | bundle.json schema |
| `installer/claude.py` | install/uninstall call | marketplace files、`claude` subprocess | filesystem、subprocess | plugin.json、marketplace.json、CLI args |
| `installer/codex.py` | install/uninstall call | skills dir；agent bundle 额外 per-role TOMLs | filesystem | per-role TOML text、skills config paths、AIQT marker |
| `installer/markers.py` | directory path | marker dataclass/bool | JSON file | `AIQT_MANAGED` schema |
| `installer/onboarding.py` | install call | credentials file | stdin/getpass/env | tushare token |
| `scripts/bump-version.py` | `bump {patch,minor,major}` | 改写多源文件、调 build | pathlib/re/subprocess | `VERSION_SOURCES`、`VALIDATION_ARGS` |

## 资源调度

| 系统资源 | 使用位置 | 原因 | 调度/控制方式 | 风险与收敛 |
|----------|----------|------|---------------|------------|
| 进程/调用栈 | 所有 CLI handler、installer、bump-version | 用户命令同步完成 | argparse → handler → return | 长 subprocess/build 阻塞当前进程。 |
| 子进程 | Claude installer、bump post-bump build | 调外部 `claude`/build 命令 | 顺序执行；失败即停 | 命令缺失/失败返回错误和重试命令。 |
| 磁盘 | `AIQT_HOME/python_path`、marketplace、Codex 文件、marker、bundle package data | runtime、安装、版本状态持久化 | mkdir/write/rmtree/copy/replace | unmanaged 目标拒绝；Claude marketplace 每次重建；路径无效由 doctor 标记，不由 env 修复。 |
| 包资源 | `importlib.resources.files` | wheel 内读取 bundle | Traversable tree | package-data 遗漏会导致安装失败；tests 覆盖 manifest/installer。 |
| stdin | onboarding | 可选采集 Tushare token | tty + no_input 判断 | 非 tty 不阻塞安装。 |
| CPU/内存 | registry docstring import | 生成 primitive 描述 | 动态 import + inspect | registry entry 出错会影响 `primitives list`；tests 覆盖 importability。 |

## 故障恢复

| 故障 | 恢复动作 | 终止原因/输出 |
|------|----------|---------------|
| 缺少 `--platform` 或 `--bundle` | 打印 required 与 available choices | `SystemExit(1)` |
| 当前 Python 不可 import AIQT | 打印 pip install 修复命令 | return 1 |
| 未知平台 | 打印 unsupported | return 2 |
| `env` 非 `python` 子命令 | 打印 only python supported | return 1 |
| unknown bundle | `load_bundle` 抛 `ValueError` | 安装中断。 |
| Claude CLI 不存在 | marketplace 已生成，打印命令 | return 1。 |
| Claude subprocess 失败 | 打印 stderr、marketplace、全部重试命令 | return subprocess code。 |
| Codex project scope | 打印 unsupported | return 1。 |
| Codex unmanaged target | 抛 `FileExistsError` 或卸载时 WARN skip | 防止破坏用户文件。 |
| Codex vertical bundle uninstall | 只删除 managed skills dir | 无 agent TOML 可删。 |
| bump-version 源版本不一致 | 抛 `VersionMismatchError` | 列出不一致文件。 |
| bump-version post-bump build 失败 | 抛 `PostBumpCommandError` | 输出失败命令、提示 rollback。 |
| `_pol_cli` 缺 fixture | 打印 editable repo 提示 | return 2。 |

## 依赖

| 方向 | 依赖 | 说明 |
|------|------|------|
| 上游 | 用户/宿主 agent、CI | 执行 `python -m ai_quant_toolkit ...` 或 `aiqt-pol`、`bump-version`。 |
| 下游 | `data._cli`、`artifacts._cli`、`_doctor`、`_registry`、`data._credentials` | CLI 分发目标与 onboarding 写 token。 |
| 下游 | `scripts/build-bundles.py` | bump-version post-bump 校验调用。 |
| 外部 | Claude Code CLI、Codex config dirs、package data | 平台安装协议和资源来源。 |

## 测试与缺口

- `tests/test_cli.py` 覆盖 primitives/env/install 参数、artifact command 注册、data-source bundle 入口。
- `tests/test_doctor.py` 覆盖 doctor runtime、Codex/Claude bundle 状态、optional dependency 状态。
- `tests/test_pol_cli.py` 覆盖 fixture 缺失/存在的退出码。
- `tests/installer/test_bundles.py` 覆盖 bundle manifest 读取。
- `tests/installer/test_claude.py` 覆盖 dry-run、缺 CLI、subprocess 成功/失败、uninstall。
- `tests/installer/test_codex.py` 覆盖 agent bundle TOML、vertical bundle skills-only、project scope fail、managed uninstall、obsolete TOML 清理。
- `tests/installer/test_markers.py` 覆盖 marker 读写和 missing marker。
- `tests/installer/test_onboarding.py` 覆盖 no-input、token arg、interactive skip。
- `tests/scripts/test_bump_version.py` 覆盖版本计算、源同步、post-bump 校验。
- 缺口：没有 PATH-level `aiqt` console script（规格非目标）；Codex project scope 明确禁用；Claude 真实 CLI 行为依赖外部版本；bundle 内容本身由 `tests/scripts/test_build_bundles.py` 间接覆盖。

## 待确认

- 无。
