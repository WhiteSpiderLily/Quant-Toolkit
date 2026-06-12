测试时避免并行（可能导致内存爆炸）
Agent tool 存在且可用，用 select:Agent 加载，避免内联执行
最多同时2个subagents工作（避免限速）关闭一个后再spawn下一个

# AIQT 底层原则

## 1. 定位

AIQT = 插件 + 计算库 + 数据接入。插件管流程/边界，计算库管确定性计算，数据接入管事实/口径。

## 2. 执行模型

- 禁止把用户研究任务设计为固定流水线。用户交互中的研究步骤不预设或强制串联。
- skill 产出状态和证据，并推荐下一步动作。
- Agent plugin 是一组 skills 和 subagents 的工具包，不是用户任务的固定流水线或阶段调度器。
- skill 可定义内部质量流程（如 executor → reviewer）来约束输出质量；这不等于用户任务流水线。
- 宿主 LLM 根据用户任务，通过工具调用选择并任意组合 skills 和 subagents。
- skill 不指定具体 agent 名；可提供 executor/reviewer subagent prompt templates 作为内部质量流程。

## 3. 跨环境

- 跨设备、跨 OS、跨编程助手。
- Python package 是可迁移内核，host 插件只是入口。
- 核心语义不绑定 Claude/Codex/IDE。
- 支持同一项目内多开编程助手：状态必须按 client session 隔离。
- 多会话写入必须显式定位目标 run/artifact。
- 共享状态只存稳定事实或 append-only 事件；需要游标时按 session 分片，避免 last-write-wins 覆盖其他助手状态。

## 4. 信任模型

信任 LLM 基于工具说明、状态、错误结构做工具选择；不信任单个 agent 最终输出。

- 工具给真实状态、结构化失败、artifact。
- LLM 可选 fallback，不可伪造事实。
- Executor 产出，Reviewer 独立查证据/边界/脚本/指标/限制。

## 5. 证据优先

- 结论必须追到输入、计算、artifact、外部引用或明确假设。
- 证据不足时，`stopped` 是正确输出。
- 失败、无效、脆弱、风险未覆盖，显式呈现。
- prompt-only 与 calculation-backed 分开。

## 6. 显式边界

不能静默改变研究语义。fallback、scope 缩小、口径变化必须记录，必要时问用户。禁止静默替换 universe、数据类型、时间口径、adjust、provider 组合；禁止 synthetic data 当证据。

## 7. SSOT

- skill 文本真源来自 `plugins/vertical-plugins/*/skills/*/SKILL.md`，通过 `scripts/build-bundles.py` 同步，不是 agent plugin 副本或安装产物。
- primitive schema 真源属于 Python 计算库。skill 下生成的 `assets/primitives.json` 由 `scripts/build-bundles.py` 从 Python schema 生成，不可手工维护。
- normalized schema 是分析真源，不是 provider raw schema。
- 用户显式输入是 scope 真源，不是 agent 猜测。
- artifact 是证据真源，不是 summary。
- 最终用户可见输出是发布真源；reviewer 输出只是主会话生成最终输出的证据之一。

## 8. Adapter 隔离

外部不稳定，内部语义稳定。用 adapter 隔离 host、provider SDK、endpoint schema、网络/代理/credentials、authoring 与安装资源。

外部变化时，改 adapter，不扩散到 stage/primitive/报告。

## 9. 计算和叙述分离

- primitive/script 产生指标和诊断。
- artifact 保存可复现实验。
- LLM 组织叙述/限制/下一步。
- Reviewer 检查叙述是否忠于计算与 artifact。

关键 claim 不能只存在于自然语言。

## 10. 小核心，多边缘

核心保持小：stage 协议、运行时发现、primitive registry、数据标准化、provider error、artifact reference。边缘扩展：host、provider、skill、backtest script、报告模板。新能力优先进边缘，不扩大 central orchestrator。

## 11. 可诊断、可复现

- doctor 读状态，不静默修复。
- install 显式选择目标。
- unmanaged 用户文件不覆盖。
- credentials 不泄露。
- live provider 状态与结论分开。
- metadata/脚本/metrics/artifact 支持复查。

## 12. 测试设计

- 当前目标是发现产品缺陷，不是发布认证。
- 采用探索性缺陷测试：case 目的清晰、相互正交，使用确定性 fixture 触发并复现目标行为。
- 测试结果记录实际行为、预期行为、证据和缺陷；不以综合通过率或发布 Gate 替代缺陷分析。

## 评审问题

- 边界是否混了插件/计算库/数据接入？
- 换设备、OS、助手后语义是否仍成立？
- 多开 Claude/Codex/IDE 时状态是否隔离？是否会覆盖其他 session？
- 写入目标是否显式？有没有依赖单一全局 current 或最近 run？
- 谁是 SSOT？
- LLM 判断是否有工具事实支撑？
- 单 agent 输出是否被 review？
- 结论能否追到证据？
- fallback 是否改变研究语义？
- 外部不稳定是否被 adapter 隔离？
- 新能力是在扩展边缘，还是扩大核心？
