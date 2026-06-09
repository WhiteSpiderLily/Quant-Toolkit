# CLI 与运行时架构图

## 概要

- **范围**: `__main__.py`、`_cli.py`、`_doctor.py`、`_registry.py`、`artifacts/_cli.py` 及其顶层命令协作。
- **主责**: 提供 `python -m ai_quant_toolkit` 命令入口，分发 install/uninstall/data/artifact/doctor/env/primitives，并暴露运行时 Python 路径、primitive 清单和 artifact evidence store。
- **主导模型**: 调用驱动；用户命令解析后同步调用目标 handler。
- **关键边界**: 入站 argv；出站 stdout/stderr、exit code、`AIQT_HOME/python_path`、诊断 JSON、project-local `.aiqt` artifact 文件。
- **风险/缺口**: CLI 不提供 PATH-level `aiqt` script；`env python` 只读取/回退路径，路径有效性由 `doctor` 判定。

## 目录树

```text
src/ai_quant_toolkit/
├── __main__.py        # 调用 _cli.main()
├── _cli.py            # 顶层 parser、命令 handler、AIQT_HOME/runtime path
├── _doctor.py         # Python、依赖、runtime registry、平台 bundle 状态
├── _registry.py       # primitive 注册表和 docstring 查询
├── data/_cli.py       # 被顶层 CLI 挂载为 `data` 子命令
└── artifacts/_cli.py  # 被顶层 CLI 挂载为 `artifact` 子命令
```

## 功能聚类

| 聚类 | 核心实体、状态迁移、协作触发点 | 边界、协议 | 资源调度、故障恢复 |
|------|----------------------------|------------|--------------------|
| 命令分发 | `build_parser()` 创建子命令；`main()` parse 后调用 `args.func(args)`。 | argv -> argparse Namespace -> handler return int。 | 同步单进程；argparse 处理缺失子命令。 |
| 安装入口 | `cmd_install/cmd_uninstall` 校验 `platform/bundle`，延迟导入平台 installer。 | 入站 install/uninstall；出站 installer return code。 | importability 失败返回 1；未知平台返回 2。 |
| 运行时发现 | `aiqt_home()`、`runtime_python()`、`write_runtime_registry()`。 | `AIQT_HOME` env 或 `~/.aiqt`；`python_path` 文本文件。 | install 时写当前 `sys.executable`；env 缺失时回退当前 Python。 |
| 诊断与 primitive | `cmd_doctor` 调 `_doctor.run()`；`cmd_primitives` 调 `primitives_as_dicts()`。 | stdout JSON/text；registry 动态 import。 | 只读诊断；primitive import/docstring 由 tests 约束。 |
| Artifact 入口 | `add_artifact_parser()` 挂载 `artifact run/agent/call`。 | argv -> `ArtifactStore` -> `.aiqt` state/manifest/events/files。 | 同步本地写入；缺 session/root、closed run、unsafe filename、overwrite 冲突返回 1。 |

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
  Install --> Installer["installer.claude / installer.codex"]
  Artifact --> ArtifactStore["artifacts._store.ArtifactStore"]
  Doctor --> DoctorMod["_doctor.run"]
  Primitives --> Registry["_registry.primitives_as_dicts"]
```

## 模块协作

### 总纲

- **主模型**: 调用驱动。
- **执行形态**: 同步 CLI handler；无后台任务。
- **扩展机制**: `add_data_parser()` 把数据命令挂到同一个 parser；不是插件发现。
- **状态承载**: argparse Namespace、`AIQT_HOME/python_path`、平台 marker 诊断结果、`.aiqt` artifact run/call 状态。
- **协议输出**: return int、stdout/stderr、JSON/text、artifact state/manifest/events/files。
- **非主模型**: 不是 command bus；命令不是对象化消息。

### 主导模型

| 主导模型 | 适用路径 | 证据锚点 | 为什么是主导 |
|----------|----------|----------|--------------|
| 调用驱动 | 全部顶层命令 | `_cli.py:build_parser/main` | parser 显式设置 `func`，`main()` 同步调用并转成 int。 |
| 调用驱动 | install/uninstall 平台选择 | `_cli.py:cmd_install/cmd_uninstall` | `platform` 参数决定导入 Claude 或 Codex installer。 |
| 调用驱动 | artifact run/call 操作 | `artifacts/_cli.py:add_artifact_parser` | artifact 子命令显式选择 `ArtifactStore` 方法。 |

### 分析轴

| 主导模型 | 触发 | 所有权 | 传递 | 时序 | 反馈 |
|----------|------|--------|------|------|------|
| 调用驱动 | 用户执行 module command | 子命令 handler | argparse Namespace | 同步 | exit code、stdout/stderr |

### 辅助机制

| 辅助机制 | 作用 | 证据锚点 | 不是主导模型的原因 |
|----------|------|----------|--------------------|
| 延迟 import installer/provider | 避免未用平台/可选依赖影响其他命令。 | `_cli.py:cmd_install`、`data/_cli.py:fetch_one_provider` | import 只服务调用目标，不选择流程。 |
| `require_option()` | 缺少 platform/bundle 时打印可选值并退出。 | `_cli.py:require_option` | 只是参数校验。 |
| `runtime_python()` | 给 skill/agent 找到安装 AIQT 的 Python。 | `_cli.py:runtime_python` | 只读路径，不调度工作。 |
| artifact session cursor | 让 Codex/Claude session 省略 `--run-id`。 | `artifacts/_store.py:resolve_run_id` | 只解析当前 run；实际写入仍由显式 artifact 子命令触发。 |

## 核心实体

| 实体 | 含义 | 存在原因 | 运行时物化 | 持久化/输出落点 | 生命周期说明 |
|------|------|----------|------------|-----------------|--------------|
| `argparse.ArgumentParser` | 顶层命令树。 | 统一所有用户入口。 | `build_parser()` 局部对象。 | 无；输出 help/error。 | 每次 CLI 调用创建一次。 |
| `AIQT_HOME/python_path` | 当前安装运行时 Python 记录。 | 已安装 skill 需知道哪个 Python 可 import AIQT。 | `Path` + 文本内容。 | `$AIQT_HOME/python_path`。 | install 覆盖写；env/doctor 读取。 |
| `PrimitiveEntry`/`REGISTRY` | 可复用 primitive 清单。 | `primitives list` 和 agent 文档发现。 | NamedTuple list。 | stdout JSON/text。 | import 时常量创建。 |
| doctor payload | 运行时、依赖、平台状态。 | 安装排障和 agent 运行前检查。 | dict。 | stdout JSON/text。 | 每次 doctor 调用重建。 |
| artifact command tree | `run/agent/call` evidence 命令。 | skill 需要落盘 metrics/code/logs/summary。 | argparse subparser + handler。 | `.aiqt/runs` 和 stdout JSON。 | 每次 CLI 调用解析一次。 |

## 状态迁移与协作触发点

| 实体/流程 | 状态载体/判定点 | 前置值/条件 | 控制流入口/触发点 | 后置值/结果 | 副作用/外部可见影响 |
|-----------|-----------------|---------------|----------|---------------|------------------------|
| CLI dispatch | `args.func` | argv 可解析且子命令存在 | `main(argv)` 显式调用 | handler return 转 int | stdout/stderr、exit code |
| install 参数校验 | `platform/bundle` | 参数可能为空 | `cmd_install/cmd_uninstall` | 缺失时 `SystemExit(1)` | stderr 列出可选值 |
| runtime registry 写入 | `python_path` | AIQT importable，平台 installer 将执行 | `cmd_install` | 文件内容为 `sys.executable` | `$AIQT_HOME/python_path` 更新 |
| env 读取 | `runtime_python()` | `python_path` 存在或缺失 | `cmd_env` | 存在则返回文件内容，否则当前 Python | stdout 打印路径 |
| doctor valid 判定 | `Path(python).exists()` | runtime path 可能缺失/无效 | `_doctor.runtime_status` | `valid` bool | JSON/text 诊断输出 |
| artifact dispatch | artifact subcommand + root/session | 子命令可解析 | `artifacts/_cli.py` handler | store method payload 或错误 | `.aiqt` 文件变化、stdout/stderr、exit code |

```mermaid
stateDiagram-v2
  [*] --> Parsed: main parses argv
  Parsed --> HandlerCalled: args.func(args)
  HandlerCalled --> RuntimeWritten: install success path
  HandlerCalled --> ArtifactWritten: artifact run/call path
  HandlerCalled --> ReadOnlyOutput: doctor/env/primitives
  HandlerCalled --> ErrorExit: missing option/import/platform failure
  RuntimeWritten --> [*]
  ArtifactWritten --> [*]
  ReadOnlyOutput --> [*]
  ErrorExit --> [*]
```

## 边界与协议

| 模块 | 入站端口 | 出站端口 | 适配器 | 协议/数据 |
|------|----------|----------|--------|-----------|
| `__main__/_cli` | module argv | stdout/stderr/exit code | argparse | command args、JSON/text |
| `_doctor` | `cmd_doctor` | stdout payload | importlib.util、filesystem | dependency bool、bundle status dict |
| `_registry` | `cmd_primitives` | rows | importlib、inspect | `{module,name,description}` dict |
| `data/_cli` | `add_data_parser` | handler return | argparse subparser | nested `data` commands |
| `artifacts/_cli` | `add_artifact_parser` | handler return | argparse subparser、ArtifactStore | nested `artifact` commands、JSON payload |

## 资源调度

| 系统资源 | 使用位置 | 原因 | 调度/控制方式 | 风险与收敛 |
|----------|----------|------|---------------|------------|
| 进程/调用栈 | 所有 CLI handler | 用户命令同步完成 | argparse -> handler -> return | 长下游调用阻塞；由下游模块处理失败。 |
| 磁盘 | `AIQT_HOME/python_path`、平台状态读取 | runtime 和安装状态持久化 | Path read/write | 路径无效由 doctor 标记，不由 env 修复。 |
| CPU/内存 | registry docstring import | 生成 primitive 描述 | 动态 import + inspect | registry entry 出错会影响 `primitives list`；tests 覆盖 importability。 |
| 磁盘 | artifact run/call store | 保存 skill evidence | project-local root 解析后写 state/manifest/events/files | 缺 `.aiqt` 或 session cursor 时返回错误；closed run 拒绝写入。 |

## 故障恢复

| 故障 | 恢复动作 | 终止原因/输出 |
|------|----------|---------------|
| 缺少 `--platform` 或 `--bundle` | 打印 required 与 available choices | `SystemExit(1)` |
| 当前 Python 不可 import AIQT | 打印 pip install 修复命令 | return 1 |
| 未知平台 | 打印 unsupported | return 2 |
| `env` 非 `python` 子命令 | 打印 only python supported | return 1 |
| artifact root/session 缺失 | 打印 `ERROR: ...` | return 1 |
| artifact closed run/overwrite/unsafe filename | 打印 `ERROR: ...` | return 1 |

## 依赖

| 方向 | 依赖 | 说明 |
|------|------|------|
| 上游 | 用户/宿主 agent | 执行 `python -m ai_quant_toolkit ...`。 |
| 下游 | `data._cli`、`artifacts._cli`、`installer.*`、`_doctor`、`_registry` | CLI 分发目标。 |
| 外部 | Python stdlib argparse/json/os/sys/pathlib | 命令解析和本地文件协议。 |

## 测试与缺口

- `tests/test_cli.py` 覆盖 primitives/env/install 参数、artifact command 注册和 data-source bundle 入口。
- `tests/artifacts/test_artifact_cli.py` 覆盖 artifact run/call/summary CLI roundtrip 与 session cursor。
- `tests/test_doctor.py` 覆盖 doctor runtime、Codex/Claude bundle 状态和 optional dependency 状态。
- `tests/test_registry.py` 覆盖 registry entry 可 import、callable、docstring schema。
- 缺口：没有 PATH-level console script，属规格非目标。

## 待确认

- 无。
