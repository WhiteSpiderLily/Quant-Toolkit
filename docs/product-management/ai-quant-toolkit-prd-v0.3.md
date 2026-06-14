# AI Quant Toolkit MVP PRD v0.3

## 1. Executive Summary

AI Quant Toolkit MVP 是面向 AI 编程工具用户的量化研究插件和计算分析库。它的核心价值是提高 AI 辅助量化研究的结果准确性，并降低用户为纠错、补算、查证和整理证据付出的人工干预成本。

AIQT 的 primitives 可类比活字印刷术：函数库是活字库，沉淀可测试、可复用、口径明确的计算单元；AI 负责梳理研究逻辑、编写处理过程、排列并调用 primitives；primitives 负责执行确定性计算并产生可复查结果。MVP 不做独立交易工作台、不做全能交易平台、不做自动投顾、不做实盘交易；可复核研究记录、报告产物和边界约束服务于准确性与低人工干预成本，而不是作为独立扩平台目标。

## 2. Product Positioning

一句话定位：

> 面向 AI 编程环境的量化研究插件和计算分析库，用场景化 skills、agent 边界、计算 primitives 和证据记录提高结果准确性，降低人工纠错、补算和复核成本。

产品形态：

> AIQT 是 plugin-first quant research toolkit，不是 standalone trading-agent workstation。

AIQT 依赖 AI 编程助手作为交互和推理入口，例如 Claude Code、Codex、Cursor 或 Windsurf；自身重点维护量化计算函数、bundle 安装包、技能入口、agent 角色说明、研究记录和报告产物。这里的 bundle 指安装和分发时使用的资源集合，围绕同一类量化研究场景组织相关 skill、agent prompt、primitive 说明和资源文件。Bundle 命名应优先采用场景名，如 signal-research、strategy-research、portfolio-management、risk-management；面向具体宿主或 agent 的安装包可在实现层映射，但不改变 PRD 中的场景命名。它不自建完整 agent loop，不把用户迁移到独立工作台，也不默认接管用户 workspace。

生态位置：

- 独立交易工作台类产品更像完整应用，自带 agent loop、CLI / Web / API / MCP server。
- multi-agent trading decision framework 更像交易决策模拟框架，产出交易决策或交易提案。
- AI-oriented quant investment platform 更像完整量化平台，覆盖数据、模型、回测、组合和执行链路。
- 金融终端 / workstation 更偏交互式金融分析、数据连接和多资产分析。
- 机构级 Python quant finance toolkit 更偏衍生品、风险管理、交易策略开发和机构 API 生态。
- AIQT 更像嵌入式开发者基础设施：依赖宿主 AI 编程助手，切入 AI coding + quant dev 的高频开发环节。
- 因此 AIQT 不以功能覆盖面和独立工作台体验作为 MVP 竞争重点，而以现有 repo 内的计算复用、证据沉淀、边界约束和低人工干预成本作为竞争重点。

AIQT 可以把外部工具、用户自有 notebook 或回测代码的结果作为 external references 纳入研究记录、报告产物和风险审查，但 MVP 不尝试替代它们成为完整平台、金融终端、交易 agent runtime 或机构 API 工具链。

MVP 不预设固定路径，而覆盖五类可独立使用、也可由用户按需组合的使用场景：

- 投资假设：整理资产、市场、行业、公司或事件相关假设，记录证据、反证和限制。
- 信号研究：定义和验证信号，检查 IC/IR、分层收益、稳定性、衰减、相关性和泄漏风险。
- 策略研究：整理策略规则、入场/出场、调仓频率、成本假设、回测摘要和异常诊断。
- 组合管理：检查组合暴露、相关性、集中度、约束冲突、再平衡影响和候选调整方向。
- 风险管理：检查风险指标、压力情境、回撤、尾部风险和整改项，给出 pass / hold / reject。

这些场景不是固定 workflow，也不要求串联执行。用户在生产运行中选择或启用对应 skill 上下文，例如直接做信号验证、回测诊断、组合检查或风险审查；前提是输入信息足够。输入不足时，对应 skill 上下文应明确说明信息缺口，而不是假装补齐上游工作。

MVP 先从中国市场做起，只覆盖中国市场股票和 ETF，不接入国外交易所，不承诺海外市场数据、策略或回测闭环。

## 3. Target Users

### Primary: 量化开发者 Quinn

Quinn 会 Python，常用 AI 编程工具辅助研究，并已有自己的 notebooks、策略代码、数据目录或回测脚本。他想在现有 repo 内更快验证投资想法，但不信任 AI 直接给出的策略和结论。

### Secondary: 投研负责人 Paul

Paul 关心研究纪律、风险边界和团队输出质量。他希望 AI 提效，但不能牺牲可解释性和可复核性。

## 4. Problem Statement

使用 AI 编程工具的量化用户需要一种能提高结果准确性、降低人工干预成本的量化研究插件和计算分析库。通用 AI 虽能快速生成分析和代码，但在量化研究中容易算错口径、遗漏必要验证、混淆假设/信号/策略/组合/风险职责，导致用户需要反复纠错、补算、查证和整理证据。

## 5. MVP Goals

- 帮用户在现有 repo 内完成投资假设、信号研究、策略研究、组合管理或风险管理中的单类场景任务
- 用 skill 和 agent 边界明确区分假设、信号、策略、组合和风险裁决
- 用可测试、可复用的量化计算 primitives 提高关键计算和诊断的准确性
- 减少用户为纠错、补算、查证和整理证据付出的人工干预成本
- 在证据不足或验证失败时停止，而不是强行生成结论
- 输出可复核研究记录或报告产物，包含结论和附件语义

## 6. MVP Agents

| Agent | Role | Output |
|-------|------|--------|
| Analyst | 看世界，提假设 | 假设、证据、反证、限制 |
| Signal Researcher | 找信号，验 alpha | 信号定义、验证结论、稳定性、泄漏风险 |
| Strategy Builder | 写策略，跑回测 | 策略规则、回测摘要、异常说明 |
| Portfolio Manager | 查组合，控暴露 | 组合暴露检查、相关性检查、集中度检查、约束冲突、候选调整方向 |
| Risk Manager | 挑风险，给裁决 | pass / hold / reject、风险说明、整改项 |

Portfolio Manager 在 MVP 中以组合检查为主：暴露检查、相关性检查、集中度检查、约束冲突和候选调整方向。候选调整方向只表达待审查的约束或暴露调整方向，不包含目标权重生成、优化建议或交易指令。不做复杂组合优化、容量建模或机构级组合归因。

## 7. Agent Boundary Rules

本节用于定义 agent 边界。各 agent 输出分三类：

- **Allowed Outputs**：当前 agent 可直接产出
- **Handoff Outputs**：当前 agent 可标记为需其他 agent 上下文处理的事项，但不能自行完成
- **Forbidden Outputs**：当前 agent 不应产出；如产出，应视为越界

| Agent | Allowed Outputs | Handoff Outputs | Forbidden Outputs |
|-------|-----------------|-----------------|-------------------|
| Analyst | 资产、市场、行业、公司、事件解释；投资假设；证据；反证；限制；数据缺口；待验证问题 | 候选驱动因子；可测试方向；需要 Signal Researcher 验证的问题 | 正式信号定义；IC/IR/分层结论；策略规则；回测结果；仓位/权重；买入卖出建议；pass/hold/reject |
| Signal Researcher | 信号定义；样本范围；预测目标；持有期；IC/IR；分层收益；稳定性；衰减；相关性；泄漏风险；valid/invalid/inconclusive | 可交给 Strategy Builder 的信号规格；需要 Analyst 重新解释的假设缺口 | 策略代码；完整交易规则；组合权重；买入卖出建议；Risk Manager 裁决；资金分配 |
| Strategy Builder | 策略规则；入场/出场；调仓频率；成本假设；策略级持仓规则；回测摘要；异常诊断；实现修复；失败原因 | 需 Signal Researcher 重新验证的信号问题；需 Risk Manager 审查的风险点；需 Portfolio Manager 处理的组合影响 | 新投资假设；新 alpha 搜索；绕过 Signal Researcher 改信号本质；组合级资金分配；pass/hold/reject；实盘下单指令 |
| Portfolio Manager | 组合暴露；相关性；集中度；约束冲突；再平衡影响检查；交易成本影响检查；组合层约束检查；候选调整方向 | 需 Risk Manager 审查的组合风险；需 Strategy Builder 修改的策略约束；需 Signal Researcher 复核的信号拥挤或相关性问题 | 发明新信号；修改策略内部逻辑；单策略回测诊断；容量建模；pass/hold/reject 风险裁决；实盘下单指令；直接投资建议 |
| Risk Manager | 风险指标；压力测试；回撤诊断；尾部风险；风险归因；pass/hold/reject；整改项；复审结论 | 交给 Strategy Builder 的策略整改要求；交给 Portfolio Manager 的组合约束整改；交给 Analyst 或 Signal Researcher 的证据缺口 | 新策略代码；修改信号定义；发明新 alpha；组合权重；收益承诺；买入卖出指令 |

Boundary Rules 的主要用途是定义角色职责、输出边界和质量评估口径，尽可能减少 agent 越界。发现越界，应视为需要修正的产品质量问题。

## 8. MVP Capabilities

MVP 保留 8 个能力：

- data-access
- factor-research
- quant-statistics
- strategy-generate
- backtest-diagnose
- portfolio-check
- risk-analysis
- research-artifact

暂不进入 MVP：

- financial-statement
- valuation-model
- technical-basic
- 期权高级能力
- DeFi / 链上分析
- 复杂技术分析流派
- 复杂组合优化
- 自动交易
- 平台导出
- 独立 Web UI / trading workstation
- broker connector
- 自主 agent runtime / agent loop

## 9. Skill Output

MVP 中，bundle 是安装和分发单位；生产运行中不做 bundle 级任务管理。用户实际选择或启用的是 skill 上下文，agent 根据 skill 说明、可用 primitives、用户输入和已有资料完成研究任务。

每个 skill 的主产物是 Markdown 研究记录或报告。代码、数据、图表、图片、日志等副产物作为附件生成，并在 Markdown 中引用。

Markdown 只统一外壳，不统一正文模板，避免不同 skill 或 agent 硬套同一种分析结构。

每个 skill output 至少表达两类语义：

- 结论：按该 skill 所属研究场景表达核心结果、证据、限制和风险。
- 附件：引用代码、数据、图表、日志等副产物。

信息不足、口径不明、风险过高等原因应作为停止原因、结论限制或风险说明呈现。

| 使用场景 | 主要 Agent | 典型 Skill Output |
|---------|------------|-------------------|
| 投资假设 | Analyst | 假设、证据、反证、限制、数据缺口 |
| 信号研究 | Signal Researcher | 信号定义、验证结果、稳定性、泄漏风险、valid/invalid/inconclusive |
| 策略研究 | Strategy Builder | 策略规则、回测摘要、异常诊断、失败原因 |
| 组合管理 | Portfolio Manager | 暴露检查、相关性检查、集中度检查、约束冲突、候选调整方向、组合限制 |
| 风险管理 | Risk Manager | pass / hold / reject、风险说明、整改项、复审结论 |

### Workspace Collaboration

AI Quant Toolkit 不要求用户迁移现有 workspace、代码、数据或组合文件。MVP 应在用户项目内保存研究记录、报告产物、历史记录、生成附件和外部资产引用。

用户已有代码、数据、组合文件作为 external references 参与研究，不被自动移动、复制或重组。AIQT 新生成的文档、图表、日志、临时代码或中间结果应与用户已有资产清楚区分，便于复核和清理。

## 10. Failure Paths

默认规则：失败时，基于当前 skill 上下文输出说明失败原因的研究记录或报告。PRD 不定义 skill 之间的流程、重试、回跳或自动串联关系；skill 内部可以有自己的质量流程。

| 使用场景 | Failure Condition | Required Output |
|---------|-------------------|-----------------|
| Analyst | 证据不足，无法形成假设 | 输出假设不足报告，并说明缺失证据或无法判断的原因 |
| Signal Researcher | 信号不显著、不稳定、疑似泄漏 | 输出信号无效或不确定报告，并说明验证结果、风险和限制 |
| Strategy Builder | 回测差、异常多、成本敏感 | 输出策略失败诊断，并说明失败原因、异常或成本敏感性 |
| Portfolio Manager | 组合暴露过高、相关性过高、集中度过高、候选调整不可执行、约束冲突 | 输出组合方案不足报告，并说明暴露、相关性、集中度或约束问题 |
| Risk Manager | reject | 输出风险拒绝报告，并说明主要风险和拒绝原因 |
| Risk Manager | hold | 输出风险暂缓报告，并说明暂缓原因和仍缺失的信息 |
| Any skill | 数据不足、口径不明、结论无法复核 | 输出说明不足以判断原因的报告 |

## 11. Product Requirements

- skill 作为生产运行中的上下文和能力说明，不作为 PRD 层面的流程节点或可调用函数建模。
- bundle 只作为安装和分发单位，不承担生产运行中的任务管理、流程编排或产物归属。
- 每个 skill 的主产物必须是 Markdown 研究记录或报告，并引用必要附件。
- Markdown 只统一外壳，不强制统一正文分析模板。
- skill output 必须表达结论和附件语义；需要区分事实、假设、推断、限制和风险。
- 没有足够依据时，必须说明不足以判断的原因，不得补造数据、口径或结论。
- skill output 必须基于当前输入、已有研究产物、附件、外部引用或 primitives 计算结果，不得新增未验证结论。
- 计算分析能力必须可测试、可复用；关键计算优先通过 primitives 完成。
- 默认在用户项目内保存研究记录、报告产物和生成附件。
- 用户已有代码、数据、组合文件默认只引用，不迁移、不复制、不重组。
- 默认从用户现有 repo、数据、代码和配置出发，不要求用户进入独立工作台。
- AIQT 不定义 skill 之间的固定流程、重试、回跳或自动串联关系。
- 策略失败、信号无效、组合方案不足和风险拒绝都是有效结果，不得包装成成功。
- 默认不输出"买入/卖出"建议、目标价、实盘下单指令或收益承诺。
- 风险审查必须独立于策略生成。

## 12. Success Metrics

- 独立量化研究任务测试集上，首次 prompt 得出的结论准确率 > 80%。
- 对首次结论有错误的任务，在用户二次 prompt 指出问题或要求复核后，结论准确率 > 95%。
- 目标用户能从研究记录或报告中复述关键结论、证据、限制和引用附件，而不是只看到自然语言结论。
- 达成研究目的所需的 prompt 次数可被记录和复查；首次错误任务在第 2 次 prompt 后纳入二次准确率统计。
- 失败、证据不足或风险过高的 case 能输出明确原因，而不是强行包装成成功策略。

## 13. Validation Plan

MVP 范围扩大前，应先运行一组独立量化研究任务测试固件。该验证不评估完整交易平台能力；只评估 AIQT 在真实 skill 上下文、primitives、研究记录和附件机制下，是否能提高结论准确率并减少达成研究目的所需的 prompt 次数。

测试方式：

- 设计 15-20 个相互独立的量化研究任务测试固件。
- 每个任务有明确的输入材料、研究目标、正确结论或判分 oracle。
- 每个任务从首次 prompt 开始记录；如首次结论有错误，允许用户用第二次 prompt 指出问题或要求复核。
- 保存 prompt、最终研究记录或报告、附件、primitives 计算结果和判分结果。
- 测试固件应覆盖投资假设、信号研究、策略研究、组合管理和风险管理五类使用场景。

任务类型至少覆盖：

- 信息充分、口径明确，可以得出有效投资假设、信号结论、策略诊断、组合检查或风险结论。
- 因子或信号研究中可以通过 primitives 得出明确 IC/IR、分层收益、稳定性或泄漏检查结论。
- 策略研究中可以基于已有规则、成交假设和回测数据得出明确绩效、成本敏感性或异常诊断。
- 组合管理中可以基于持仓、行业、相关性或约束数据得出明确暴露、集中度、相关性或约束检查结论。
- 风险管理中可以基于策略、回测或组合方案得出明确 pass / hold / reject 结论。
- 信息不足或口径不明，不能得出有效结论。
- 因子疑似未来函数或样本泄漏。
- 回测收益受换手、成本、异常值或回撤影响。
- 组合集中度、相关性、行业暴露或约束冲突。

评估维度只保留两项：

- 准确率：结论是否符合 oracle 或人工判分标准。
- prompt 次数：达成正确研究结论所需的 prompt 次数。

继续投入条件：

- 15-20 个独立任务中，首次 prompt 结论准确率 > 80%。
- 对首次结论有错误的任务，二次 prompt 后结论准确率 > 95%。

详细测试固件、判分表和测试记录不写入 PRD，单独放在 product-management validation 文档中维护。

## 14. Out of Scope

MVP 不做：

- 自动实盘交易
- 自动下单
- 投资建议
- 复杂组合优化
- 机构级组合归因
- 容量建模
- 机构审批流
- 多用户权限
- 自动迁移或重组用户 workspace
- 全市场全资产覆盖
- 国外交易所接入
- 高级衍生品
- 复杂技术分析体系
- 海外市场数据、策略和回测闭环
- 完整量化投资平台（如数据平台、ML pipeline、order execution 全链路）
- 金融终端 / standalone workstation / 独立 Web UI
- multi-agent trading decision framework
- 机构 API 工具链或衍生品 structuring 平台
- broker connector
- 自主 agent runtime / agent loop

## 15. Product Principles

- 准确性优先于看似智能的自然语言输出。
- 降低人工纠错、补算、查证和整理证据成本，优先于扩展功能覆盖面。
- 可测试、可复用、口径明确的 primitives 优先于 prompt-only 推理。
- skill 是生产运行中的上下文和能力说明，不是 PRD 层面的流程节点。
- bundle 只服务安装和分发，不承担生产运行中的任务管理。
- 研究记录、报告产物、附件和 primitives 计算结果优先于单纯自然语言结论。
- 默认从用户现有 repo、数据、代码和配置出发，不迁移、不重组用户资产。
- 研究辅助，不做投顾，不输出买入/卖出建议、目标价、实盘下单指令或收益承诺。
- 可集成外部研究工具，但不替代完整平台、金融终端、交易 agent runtime 或机构 API 工具链。

## 16. v1.1+ Backlog

- 海外市场支持
- 财报分析
- 估值模型
- 复杂组合优化
- 组合绩效归因
- 容量建模
- 期权策略
- 加密和链上分析
- 技术分析扩展
- 团队协作
- 策略平台导出
- 研究模板市场
- 独立工作台或 MCP server（仅在插件和计算库价值验证后评估）

## 17. Final MVP Definition

MVP 成功不是"AI 生成赚钱策略"。

MVP 成功是：用户在现有 AI 编程环境和量化 repo 中提出一个投资想法或研究问题后，产品能通过 skill 和计算分析库帮助他产出可复核的 Markdown 研究记录或报告；不成立、证据不足或风险过高时，能明确停止并说明原因。
