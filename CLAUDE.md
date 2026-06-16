测试时避免并行（可能导致内存爆炸）
Agent tool 存在且可用，用 select:Agent 加载，避免内联执行
最多同时2个subagents工作（避免限速）关闭一个后再spawn下一个
tool result 或者 user prompt 大于300行时，使用 mcp__headroom_compress 工具压缩，需要获取压缩前的结果时，使用 mcp__headroom_retrieve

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

## 9. 计算和叙述分离

- primitive/script 产生指标和诊断。
- artifact 保存可复现实验。
- LLM 组织叙述/限制/下一步。
- Reviewer 检查叙述是否忠于计算与 artifact。

关键 claim 不能只存在于自然语言。

## 10. 失败路径

失败不是异常结尾，而是有效研究产物。默认基于当前 skill 上下文输出说明失败原因的 Markdown 研究记录或报告；不定义 skill 之间的固定流程、重试、回跳或自动串联。

- Analyst 证据不足：输出假设不足报告，说明缺失证据或无法判断原因。
- Signal Researcher 信号不显著、不稳定、疑似泄漏：输出无效或不确定报告，说明验证结果、风险和限制。
- Strategy Builder 回测差、异常多、成本敏感：输出策略失败诊断，说明失败原因、异常或成本敏感性。
- Portfolio Manager 暴露、相关性、集中度、候选调整可执行性或约束冲突失败：输出组合方案不足报告。
- Risk Manager `reject` / `hold`：输出风险拒绝或暂缓报告，说明主要风险、暂缓原因、整改项或缺失信息。
- Any skill 数据不足、口径不明、结论无法复核：输出不足以判断原因；不得补造数据、口径或结论。

## 11. 产品要求

- skill 是生产运行中的上下文和能力说明，不是 PRD 层面的流程节点或可调用函数。
- bundle 只负责安装和分发，不承担生产运行中的任务管理、流程编排或产物归属。
- 每个 skill 主产物必须是 Markdown 研究记录或报告，并引用代码、数据、图表、日志等附件。
- Markdown 只统一外壳，不强制统一正文分析模板。
- skill output 必须区分事实、假设、推断、限制和风险，并表达结论和附件语义。
- 输出必须基于当前输入、已有研究产物、附件、外部引用或 primitives 计算结果。
- 关键计算优先通过可测试、可复用、口径明确的 primitives 完成。
- 默认在用户项目内保存研究记录、报告产物和生成附件；用户已有代码、数据、组合文件默认只引用，不迁移、不复制、不重组。
- 默认从用户现有 repo、数据、代码和配置出发，不要求进入独立工作台。
- 策略失败、信号无效、组合方案不足和风险拒绝都是有效结果，不得包装成成功。
- 默认不输出买入/卖出建议、目标价、实盘下单指令或收益承诺。
- 风险审查必须独立于策略生成。

## 12. 成功指标

- 独立量化研究任务测试集中，首次 prompt 结论准确率 > 80%。
- 首次结论错误的任务，在用户二次 prompt 指出问题或要求复核后，结论准确率 > 95%。
- 目标用户能从研究记录或报告中复述关键结论、证据、限制和引用附件。
- 达成研究目的所需 prompt 次数必须可记录、可复查；首次错误任务第 2 次 prompt 后纳入二次准确率统计。
- 失败、证据不足或风险过高的 case 必须输出明确原因，不得强行包装成成功策略。

## 13. 验证计划与评审问题

MVP 扩范围前，先运行 15-20 个独立量化研究任务测试固件。验证不评估完整交易平台能力，只评估真实 skill 上下文、primitives、研究记录和附件机制能否提高结论准确率并减少 prompt 次数。

- 每个任务有明确输入材料、研究目标、正确结论或判分 oracle。
- 每个任务从首次 prompt 开始记录；首次错误时，允许第二次 prompt 指出问题或要求复核。
- 保存 prompt、最终研究记录或报告、附件、primitives 计算结果和判分结果。
- 固件覆盖投资假设、信号研究、策略研究、组合管理、风险管理。
- case 覆盖信息充分、信息不足或口径不明、未来函数或样本泄漏、成本/换手/异常值/回撤影响、集中度/相关性/行业暴露/约束冲突。
- 评估只保留准确率和 prompt 次数；测试记录放 product-management validation 文档，不写入 PRD。

评审时追加检查：

- 边界是否混了插件、计算库、数据接入？
- skill 或 bundle 是否被做成固定用户任务流水线？
- 写入目标是否显式？多开 Claude/Codex/IDE 时是否按 client session 隔离？
- 结论能否追到输入、primitive 计算、artifact、附件、外部引用或明确假设？
- 失败、无效、证据不足是否被当作有效结果，而不是包装成成功？
- fallback、scope 缩小、数据口径变化是否显式记录？
- 是否静默替换 universe、数据类型、时间口径、adjust 或 provider 组合？
- 是否默认输出投资建议、收益承诺、目标权重或实盘下单指令？
- 风险审查是否独立于策略生成？
- 新能力是在扩展边缘，还是扩大核心？
