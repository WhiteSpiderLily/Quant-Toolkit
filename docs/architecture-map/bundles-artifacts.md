# Bundle 与 Artifact 架构图

## 概要

- **范围**: `src/ai_quant_toolkit/bundles/` package data、`src/ai_quant_toolkit/artifacts/writer.py`，以及 bundle 与 installer 的资源关系。
- **主责**: 把 agent/skill Markdown 和 bundle manifest 打包进 wheel，供安装器复制到 Claude/Codex；提供最小文本 artifact 写入 helper。
- **主导模型**: 扩展点驱动用于 bundle 安装资源；调用驱动用于 artifact 写入。
- **关键边界**: bundle 入站来自生成流程和 package data；出站到平台 marketplace/skills 目录；artifact 入站为 root/relative_path/content，出站为本地文本文件。
- **风险/缺口**: 项目规则声明 `vertical-plugins` 是 skill 内容 SSOT，`src/ai_quant_toolkit/bundles/` 是生成/打包资源；artifact helper 不做路径逃逸防护或重试。

## 目录树

```text
src/ai_quant_toolkit/
├── bundles/
│   ├── data-source/
│   │   ├── bundle.json
│   │   └── skills/data-access/
│   ├── signal-research/
│   ├── signal-researcher/
│   │   ├── agents/signal-researcher.md
│   │   └── skills/
│   ├── strategy-builder/
│   │   ├── agents/strategy-builder.md
│   │   └── skills/
│   └── strategy-research/
└── artifacts/
    └── writer.py       # write_text_artifact()
```

## 功能聚类

| 聚类 | 核心实体、状态迁移、协作触发点 | 边界、协议 | 资源调度、故障恢复 |
|------|----------------------------|------------|--------------------|
| Bundle manifest | `bundle.json` 声明 bundle、plugin_name、kind、version、agents、skills、skill_sources。 | JSON package data -> `Bundle` dataclass。 | 安装时同步读取；未知/缺失 manifest 抛错。 |
| Agent/skill resources | Markdown agent/skill 和 provider assets。 | package data -> Claude marketplace/Codex skills dir。 | installer 复制；内容真源不在 `src`。 |
| Bundle package inclusion | pyproject package-data 包含 `**/*.md`、`**/*.json`、`**/*.toml`。 | wheel/package boundary。 | setuptools 打包；遗漏会影响安装资源可用性。 |
| Artifact writer | `write_text_artifact(root, relative_path, content)`。 | Python call -> text file + ref dict。 | mkdir parents 后 write_text；异常由 caller 承担。 |

## 架构图

```mermaid
graph TD
  Source["vertical-plugins / agent-plugins source"] -.生成.-> Bundles["src/ai_quant_toolkit/bundles"]
  Bundles --> Manifest["bundle.json"]
  Bundles --> AgentSkill["agents/*.md / skills/*"]
  Installer["installer.bundles + platform installers"] --> Bundles
  Installer --> Claude["Claude marketplace"]
  Installer --> Codex["Codex agent/skills files"]
  Caller["Python caller"] --> Artifact["write_text_artifact"]
  Artifact --> File["artifact text file"]
```

## 模块协作

### 总纲

- **主模型**: 扩展点驱动用于 bundle；调用驱动用于 artifact helper。
- **执行形态**: bundle 静态资源被 installer 同步读取/复制；artifact 同步写文本文件。
- **扩展机制**: Claude/Codex 通过 agent/skill 文件加载扩展；AIQT 不在运行时解释 skill。
- **状态承载**: `bundle.json`、agent/skill Markdown、provider asset Markdown、artifact ref dict。
- **协议输出**: platform extension files、text artifact file、`{"type","path","name"}` dict。
- **非主模型**: bundle 不是动态插件扫描系统；artifact writer 不是 artifact 管理平台。

### 主导模型

| 主导模型 | 适用路径 | 证据锚点 | 为什么是主导 |
|----------|----------|----------|--------------|
| 扩展点驱动 | bundle 安装资源 | `bundles/*/bundle.json`、`installer/bundles.py` | installer 把资源投放到宿主扩展点，宿主后续加载。 |
| 调用驱动 | artifact 写入 | `artifacts/writer.py:write_text_artifact` | caller 显式传 root/path/content，函数立即写文件并返回。 |

### 分析轴

| 主导模型 | 触发 | 所有权 | 传递 | 时序 | 反馈 |
|----------|------|--------|------|------|------|
| 扩展点驱动 | install 命令 | bundle/plugin/platform 扩展点 | package resource tree | 安装同步，宿主加载后续发生 | copied files、platform install status |
| 调用驱动 | Python caller | target path | root、relative_path、content | 同步 | ref dict 或文件写入异常 |

### 辅助机制

| 辅助机制 | 作用 | 证据锚点 | 不是主导模型的原因 |
|----------|------|----------|--------------------|
| `skill_sources` | 记录技能内容来源，如 `vertical://data-source`。 | `bundles/*/bundle.json` | 只说明生成来源，不驱动安装流程。 |
| package-data 配置 | 保证 Markdown/JSON/TOML 入 wheel。 | `pyproject.toml` | 打包声明，不是运行时协作。 |
| provider asset Markdown | 给 `data-access` skill 提供 provider 规则。 | `bundles/*/skills/data-access/assets/*.md` | 文档资源由宿主 agent 阅读，不由 Python 执行。 |

## 核心实体

| 实体 | 含义 | 存在原因 | 运行时物化 | 持久化/输出落点 | 生命周期说明 |
|------|------|----------|------------|-----------------|--------------|
| `bundle.json` | 每个 bundle 的安装 manifest。 | 安装器需要明确 plugin_name/kind/skills/agents。 | JSON dict -> `Bundle` dataclass。 | package data、platform manifest 派生。 | 生成后随 wheel 发布，安装时读取。 |
| Agent Markdown | stage controller agent 描述和 skills 清单。 | Codex/Claude host 需要 agent 配置。 | text resource。 | Claude marketplace/Codex agent TOML 或 copied files。 | 安装时复制/渲染。 |
| Skill Markdown/assets | stage/data/research 操作规则。 | host agent 运行时使用。 | text resource。 | platform skills dir/plugin package。 | 安装时复制，host 加载。 |
| Artifact ref dict | 写入 artifact 后的最小引用。 | caller 需要知道生成文件路径和名称。 | dict。 | 函数返回；文件落在 root/relative_path。 | 每次写入创建。 |

## 状态迁移与协作触发点

| 实体/流程 | 状态载体/判定点 | 前置值/条件 | 控制流入口/触发点 | 后置值/结果 | 副作用/外部可见影响 |
|-----------|-----------------|---------------|----------|---------------|------------------------|
| bundle resource read | manifest/resource path | package data 存在 | `load_bundle()`/`bundle_root()` | `Bundle` 和 Traversable root | 无 |
| platform copy | destination tree | install 开始，目标平台路径选定 | installer 调 `copy_resource_tree` | files copied | platform 目录新增/覆盖 managed 资源 |
| agent config render | skills list | bundle kind 为 agent | `render_agent_toml` | TOML text | Codex agent file 可见 |
| artifact write | target path | root/path/content 给定 | `write_text_artifact` | text file 写入，ref dict 返回 | 本地 artifact 文件可见 |

```mermaid
stateDiagram-v2
  [*] --> PackagedResource
  PackagedResource --> BundleLoaded: install reads bundle.json
  BundleLoaded --> PlatformCopied: installer copies resources
  PlatformCopied --> HostLoadable
  [*] --> ArtifactRequested
  ArtifactRequested --> ArtifactWritten
  ArtifactWritten --> [*]
  HostLoadable --> [*]
```

## 边界与协议

| 模块 | 入站端口 | 出站端口 | 适配器 | 协议/数据 |
|------|----------|----------|--------|-----------|
| `bundles/` package data | installer resource read | copied resources | importlib.resources | JSON/Markdown/TOML。 |
| bundle manifests | `load_bundle` | `Bundle` dataclass | json | bundle schema。 |
| agent/skill resources | platform installer | host platform extension files | filesystem copy/render | Markdown、Codex TOML、Claude plugin files。 |
| `artifacts/writer.py` | Python call | text file/ref dict | Path | UTF-8 text。 |

## 资源调度

| 系统资源 | 使用位置 | 原因 | 调度/控制方式 | 风险与收敛 |
|----------|----------|------|---------------|------------|
| 磁盘 | bundle copy、artifact write | 安装资源和输出持久化 | mkdir/write/copy | artifact 不防 path traversal；caller 负责 root/path 安全。 |
| 包资源 | `importlib.resources.files` | wheel 内读取 bundle | Traversable tree | package-data 遗漏会导致安装失败；tests 覆盖部分 manifest。 |
| 调用栈 | artifact helper | 同步写入 | direct call | write 异常直接冒泡。 |

## 故障恢复

| 故障 | 恢复动作 | 终止原因/输出 |
|------|----------|---------------|
| bundle manifest 缺失 | `load_bundle` 抛 `ValueError` | 安装中断。 |
| package resource copy 失败 | 异常冒泡到 installer | 安装失败。 |
| artifact 目标不可写 | `write_text_artifact` 异常冒泡 | caller 处理。 |
| skill 内容陈旧 | 按项目规则改 `vertical-plugins` 后同步/生成 | 不直接改 `src/ai_quant_toolkit/bundles`。 |

## 依赖

| 方向 | 依赖 | 说明 |
|------|------|------|
| 上游 | installer、agent hosts、用户脚本 | 读取 bundle 或写 artifact。 |
| 下游 | filesystem、importlib.resources | 资源复制和文本写入。 |
| 外部 | vertical-plugins/agent-plugins 生成流程 | bundle 内容真源。 |

## 测试与缺口

- `tests/installer/test_bundles.py` 和平台 installer tests 间接覆盖 bundle manifest 和复制路径。
- `tests/artifacts/test_writer.py` 覆盖文本 artifact 写入和 ref dict。
- `tests/scripts/test_build_bundles.py` 覆盖生成流程，但目标不在本 `src` 文档深挖范围。
- 缺口：artifact writer 是最小 helper，不做清单管理、去重、权限隔离或路径安全检查。

## 待确认

- 无。
