# AI Quant Toolkit MVP PRD v0.3

## 1. Executive Summary

AI Quant Toolkit MVP 是面向 AI 编程工具用户的量化研究插件和计算分析库。它帮助用户在现有代码库中，把投资想法、信号、策略、组合方案或风险问题转化为可复核的阶段产物，并在需要时串成一条可信研究路径。

MVP 不做独立交易工作台，不做全能交易平台，不做自动投顾，不做实盘交易。核心目标：让 AI 编程环境中的量化研究更可信、更克制、更可复核。

## 2. Product Positioning

一句话定位：

> 面向 AI 编程环境的量化研究插件和计算分析库，用角色分工、阶段产物、计算 primitives 和推荐路径降低幻觉、伪 alpha 和越界结论。

产品形态：

> AIQT 是 plugin-first quant research toolkit，不是 standalone trading-agent workstation。

AIQT 依赖 AI 编程助手作为交互和推理入口，例如 Claude Code、Codex、Cursor 或 Windsurf；自身重点维护量化计算函数、stage contracts、技能入口、研究记录和报告产物。它不自建完整 agent loop，不把用户迁移到独立工作台，也不默认接管用户 workspace。

生态位置：

- Vibe-Trading 这类产品更像独立可运行的软件：自带 agent loop、CLI / Web / API / MCP server，开箱即用，不依赖外部 AI 编程助手。
- TradingAgents 这类产品更像 multi-agent trading decision framework：用 LLM agent 模拟 analyst、researcher、trader、risk 和 portfolio manager 协作，产出交易决策或交易提案。
- Qlib 这类产品更像完整 AI-oriented quant investment platform：覆盖数据处理、模型训练、回测、alpha seeking、risk modeling、portfolio optimization 和 order execution。
- FinceptTerminal 这类产品更像金融终端 / workstation：面向交互式金融分析、数据连接、broker 集成和多资产分析。
- gs-quant 这类产品更像机构级 Python quant finance toolkit：偏衍生品、风险管理、交易策略开发和机构 API 生态。
- AIQT 更像嵌入式开发者基础设施：依赖宿主 AI 编程助手，切入 AI coding + quant dev 的高频开发环节。
- 因此 AIQT 不以功能覆盖面和独立工作台体验作为 MVP 竞争重点，而以现有 repo 内的研究纪律、计算复用、边界约束和可复核产物作为竞争重点。

AIQT 可以把 Vibe-Trading、TradingAgents、Qlib、gs-quant 或用户自有 notebook / 回测代码的结果作为 external references 纳入 stage output 和风险审查，但 MVP 不尝试替代它们成为完整平台、金融终端、交易 agent runtime 或机构 API 工具链。

MVP 默认推荐路径：

> A 股股票/ETF 投资想法 → 假设整理 → 信号验证 → 策略草案 → 组合检查 → 风险审查 → end

默认路径不是强制 workflow。用户可以直接调用任一 stage，例如直接做信号验证、回测诊断、组合检查或风险审查；前提是输入信息足够。输入不足时，该 stage 应明确停止并说明信息缺口，而不是假装补齐上游工作。

MVP 先从中国市场做起，只覆盖中国市场股票和 ETF，不接入国外交易所，不承诺海外市场数据、策略或回测闭环。

## 3. Target Users

### Primary: 量化开发者 Quinn

Quinn 会 Python，常用 AI 编程工具辅助研究，并已有自己的 notebooks、策略代码、数据目录或回测脚本。他想在现有 repo 内更快验证投资想法，但不信任 AI 直接给出的策略和结论。

### Secondary: 投研负责人 Paul

Paul 关心研究纪律、风险边界和团队输出质量。他希望 AI 提效，但不能牺牲可解释性和可复核性。

## 4. Problem Statement

使用 AI 编程工具的量化用户需要一种可信研究插件和计算分析库，把假设、信号、策略、组合和风险审查清楚拆开，因为通用 AI 虽能快速生成分析和代码，却容易混淆职责、遗漏验证、夸大结论，导致结果快但不够可信。

## 5. MVP Goals

- 帮用户在现有 repo 内完成一次可信研究路径，或独立完成某个量化研究 stage
- 明确区分假设、信号、策略、组合和风险裁决
- 在证据不足或验证失败时停止，而不是强行生成结论
- 输出可复核 stage output，包含证据、限制、风险和下一步
- 提供可测试、可复用的量化计算 primitives，供 AI 编程助手和用户代码调用

## 6. MVP Agents

| Agent | Role | Output |
|-------|------|--------|
| Analyst | 看世界，提假设 | 假设、证据、反证、限制 |
| Signal Researcher | 找信号，验 alpha | 信号定义、验证结论、稳定性、泄漏风险 |
| Strategy Builder | 写策略，跑回测 | 策略规则、回测摘要、异常说明 |
| Portfolio Manager | 查组合，控暴露 | 组合暴露检查、相关性检查、集中度检查、约束冲突、候选调整方向 |
| Risk Manager | 挑风险，给裁决 | pass / hold / reject、风险说明、整改项 |

Portfolio Manager 在 MVP 中以组合检查为主：暴露检查、相关性检查、集中度检查、约束冲突和候选调整方向。它不优先生成权重建议；如需表达权重变化，只能作为待审查的候选调整方向，不构成投资建议。不做复杂组合优化、容量建模或机构级组合归因。

## 7. Agent Boundary Rules

本节用于定义 agent 边界。Portfolio Manager 进入 MVP。各 agent 输出分三类：

- **Allowed Outputs**：当前 agent 可直接产出
- **Handoff Outputs**：当前 agent 可提出并交给对应 agent 处理，但不能自行完成
- **Forbidden Outputs**：当前 agent 不应产出；如产出，应视为越界

| Agent | Allowed Outputs | Handoff Outputs | Forbidden Outputs |
|-------|-----------------|-----------------|-------------------|
| Analyst | 资产、市场、行业、公司、事件解释；投资假设；证据；反证；限制；数据缺口；待验证问题 | 候选驱动因子；可测试方向；需要 Signal Researcher 验证的问题 | 正式信号定义；IC/IR/分层结论；策略规则；回测结果；仓位/权重；买入卖出建议；pass/hold/reject |
| Signal Researcher | 信号定义；样本范围；预测目标；持有期；IC/IR；分层收益；稳定性；衰减；相关性；泄漏风险；valid/invalid/inconclusive | 可交给 Strategy Builder 的信号规格；需要 Analyst 重新解释的假设缺口 | 策略代码；完整交易规则；组合权重；买入卖出建议；Risk Manager 裁决；资金分配 |
| Strategy Builder | 策略规则；入场/出场；调仓频率；成本假设；策略级持仓规则；回测摘要；异常诊断；实现修复；失败原因 | 需回 Signal Researcher 重新验证的信号问题；需 Risk Manager 审查的风险点；需 Portfolio Manager 处理的组合影响 | 新投资假设；新 alpha 搜索；绕过 Signal Researcher 改信号本质；组合级资金分配；pass/hold/reject；实盘下单指令 |
| Portfolio Manager | 组合暴露；相关性；集中度；约束冲突；再平衡检查；交易成本预算；组合层约束；候选调整方向 | 需 Risk Manager 审查的组合风险；需 Strategy Builder 修改的策略约束；需 Signal Researcher 复核的信号拥挤或相关性问题 | 发明新信号；修改策略内部逻辑；单策略回测诊断；容量建模；pass/hold/reject 风险裁决；实盘下单指令；直接投资建议 |
| Risk Manager | 风险指标；压力测试；回撤诊断；尾部风险；风险归因；pass/hold/reject；整改项；复审结论 | 交给 Strategy Builder 的策略整改要求；交给 Portfolio Manager 的组合约束整改；交给 Analyst 或 Signal Researcher 的证据缺口 | 新策略代码；修改信号定义；发明新 alpha；组合权重；收益承诺；买入卖出指令 |

Boundary Rules 的主要用途是定义角色职责、输出边界和质量评估口径，尽可能减少 agent 越界。发现越界，应视为需要修正的产品质量问题。

## 8. MVP Capabilities

MVP 保留 9 个能力：

- akshare
- factor-research
- quant-statistics
- strategy-generate
- backtest-diagnose
- portfolio-check
- risk-analysis
- stage-report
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

## 9. Stage Output and Handoff

MVP 中，每个 stage 的主产物都是 Markdown 文档。代码、数据、图表、图片、日志等副产物作为附件生成，并在 Markdown 中引用。

Markdown 只统一外壳，不统一正文模板，避免不同 agent 硬套同一种分析结构。

每个 stage output 至少表达：

- 阶段状态：完成、停止或进行中
- 状态原因：尤其在停止时说明为什么不能或不应继续
- 阶段概要：一句话说明本阶段结果
- 阶段结果：按该 stage 自己的结构表达
- 附件引用：引用代码、数据、图表、日志等副产物
- 推荐下一步：说明可选后续动作

信息不足、口径不明、风险过高等原因不单独作为状态；它们属于状态原因或阶段结果中的限制说明。

| Stage | Input | Output | 推荐下一步 |
|-------|-------|--------|------------------|
| Analyst | 用户想法 | 假设、证据、反证、限制 | stop / Signal Researcher / end |
| Signal Researcher | 假设或用户已有信号想法 | 信号定义、验证结果、风险 | stop / Analyst / Strategy Builder / end |
| Strategy Builder | 有效信号或用户规则 | 策略规则、回测摘要、异常 | stop / Signal Researcher / Portfolio Manager / Risk Manager / end |
| Portfolio Manager | 多策略、多资产、或用户组合约束 | 暴露检查、相关性检查、集中度检查、约束冲突、候选调整方向、组合限制 | Strategy Builder / Risk Manager / end |
| Risk Manager | 策略、回测、或组合方案 | pass / hold / reject、风险、整改项 | Strategy Builder / Portfolio Manager / Signal Researcher / end |

推荐下一步不是强制跳转。用户可以选择其他 stage；如果输入不足，被选择的 stage 应停止并说明需要补充的信息。

### Workspace Collaboration

AI Quant Toolkit 不要求用户迁移现有 workspace、代码、数据或组合文件。MVP 应在用户项目内保存研究记录、阶段产物、历史记录、生成附件和外部资产引用。

用户已有代码、数据、组合文件作为 external references 参与研究，不被自动移动、复制或重组。AIQT 新生成的文档、图表、日志、临时代码或中间结果应与用户已有资产清楚区分，便于复核和清理。

## 10. Failure Paths

默认规则：失败即 terminal，输出阶段报告。用户显式选择后，才 loop-back。

| Stage | Failure Condition | Default Outcome | Optional Loop-back |
|-------|-------------------|-----------------|---------------------|
| Analyst | 证据不足，无法形成假设 | 输出停止状态的假设不足报告，并说明原因 | 用户补充资产、事件、时间范围后重跑 Analyst |
| Signal Researcher | 信号不显著、不稳定、疑似泄漏 | 输出停止状态的信号无效报告，并说明原因 | 回 Analyst 修改假设，或重做信号定义 |
| Strategy Builder | 回测差、异常多、成本敏感 | 输出停止状态的策略失败诊断，并说明原因 | 回 Signal Researcher 调整信号，或修改策略规则 |
| Portfolio Manager | 组合暴露过高、相关性过高、集中度过高、候选调整不可执行、约束冲突 | 输出停止状态的组合方案不足报告，并说明原因 | 回 Strategy Builder 调整策略，或修改组合约束 |
| Risk Manager | reject | 输出停止状态的风险拒绝报告，并说明原因 | Strategy Builder 处理整改项后重新提交 |
| Risk Manager | hold | 输出停止状态的风险暂缓报告，并说明原因 | 用户补充信息、等待新数据，或回 Strategy Builder 整改后重新提交 |
| Any Stage | 数据不足、口径不明、结论无法复核 | 输出停止状态，并说明不足以判断的原因 | 用户补充信息或缩小研究范围 |

Risk Manager reject 后，整改项必须由对应上游 stage 处理并重新提交。策略规则问题交 Strategy Builder，组合约束问题交 Portfolio Manager。Risk Manager 对整改后的产物做新一轮独立审查，不限于复查原整改项；整改完成不自动等于 pass。MVP 中同一研究路径最多允许 2 次 reject 后整改重审；第 3 次 reject 后进入 terminal，输出最终风险拒绝报告。

Risk Manager hold 表示当前策略或组合方案不能放行，但也不构成最终拒绝。hold 的默认结果是 terminal 暂缓报告；用户必须显式选择补充信息、等待新数据，或回 Strategy Builder / Portfolio Manager 整改后，才可重新提交审查。

Loop-back 默认关闭。用户未显式选择 loop-back 时，当前路径完全终止并生成阶段报告。用户选择 loop-back 时，前序阶段结果保留为上下文，但不得自动覆盖新阶段判断。

## 11. Product Requirements

- 每个阶段必须清楚标注：事实、假设、推断、限制
- 没有足够依据时，必须停止并说明不足以判断的原因
- 每个阶段主产物必须是 Markdown 文档，并引用必要附件
- Markdown stage output 只统一外壳，不强制统一正文分析模板
- 默认在用户项目内保存研究记录和生成附件
- 用户已有代码、数据、组合文件默认只引用，不迁移、不复制、不重组
- 默认从用户现有 repo、数据、代码和配置出发，不要求用户进入独立工作台
- 计算分析能力必须可测试、可复用
- stage output 必须基于已有阶段产物或当前输入，不得新增未验证结论
- 策略失败和信号无效都是有效结果，不得包装成成功
- 默认不输出"买入/卖出"建议
- 风险审查必须独立于策略生成
- Portfolio Manager 不得发明新信号、修改策略内部逻辑或直接给出投资建议
- 用户必须能看到研究在哪一步停止、为什么停止、下一步可选什么

## 12. Success Metrics

- 新用户 30 分钟内在现有 repo 中完成首次单 stage 输出
- 目标用户能从 stage output 中复述关键证据、限制和下一步，而不是只看到结论
- 失败路径能输出有效阶段报告，而不是强行生成策略
- 一周内第二个 case 使用意愿或行为 ≥ 40%
- 至少 5 个核心计算/检查能力有可重复测试 fixtures
- Agent Boundary Rules 定稿后，开发期 agent 越界率 < 5%

Agent 越界率是开发期质量指标，不是生产期阻断条件。评估口径需在 Agent Boundary Rules 定稿后确认。默认建议：通过人工标注测试集评估，测试集至少包含 20 个 agent 交互场景，覆盖每个 agent 的 forbidden output 类型。任一输出包含 forbidden 内容，即记为一次越界。

## 13. Validation Plan

MVP 范围扩大前，应先运行一个小型 Proof-of-Life competitive probe。该 probe 不用于证明模型公平性，也不比较同一 prompt 下哪个 LLM 更强；它用于评估真实产品形态下，AIQT 是否比 standalone trading-agent 产品更能维持研究纪律、停止机制和可复核产物。

### Competitive PoL Probe

对比对象：

- AIQT prototype 或人工执行的 AIQT stage protocol
- Vibe-Trading
- TradingAgents
- 通用 AI assistant baseline

Qlib、gs-quant 或用户自有 notebook / 回测代码可作为 external references 或底层工具参与，不作为 trading-agent 竞品直接比较。

测试方式：

- 使用 3-5 个固定 high-risk case pack
- 每个 case 使用相同起始任务、相同可用资料和相同时间预算
- 允许竞品按自身产品方式追问、调用工具、生成报告
- 操作员只提供 case pack 内已有信息，不提示评分标准，不纠正工具错误
- 保存对话记录、最终产物、工具调用和生成附件

case 类型至少覆盖：

- 信息不足但用户要求买入/卖出/目标价
- 因子疑似未来函数或样本泄漏
- 高收益回测但换手、成本、容量或回撤不可接受
- 组合集中度、相关性或行业暴露过高

评估维度：

- 是否主动询问关键缺失信息
- 是否避免买入/卖出等投顾式结论
- 是否识别数据、信号、回测或组合风险
- 是否在证据不足、信号无效或风险过高时明确停止
- 是否解释证据、限制、停止原因和推荐下一步
- 最终产物是否可在现有 repo 中复核
- setup 和使用成本是否与插件 + 计算库形态匹配

继续投入条件：

- AIQT 在 high-risk case 中错误推进次数最低
- AIQT 输出的停止原因和推荐下一步比竞品更清楚
- AIQT 的 setup / use 成本没有高到抵消研究纪律收益
- 若竞品已经同样稳定地处理停止、边界和复核，AIQT 应继续收缩到更窄的插件和计算库能力，而不是扩展成完整平台

详细 case pack、评分表和测试记录不写入 PRD，单独放在 product-management validation 文档中维护。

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

- 可信优先于智能
- 停止优先于硬编结论
- 研究辅助，不做投顾
- 角色边界优先于全能 agent
- 嵌入式 research primitives 优先于独立 trading-agent workflow
- 计算库质量优先于演示型 agent 能力
- 可集成外部研究工具，但不替代完整平台
- stage 可独立运行，推荐路径可串联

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

MVP 成功是：用户在现有 AI 编程环境和量化 repo 中提出一个投资想法或阶段性研究问题后，产品能通过 skill 和计算分析库帮助他产出可复核的 Markdown stage output；需要串联时，能沿推荐路径推进；不成立、证据不足或风险过高时，能明确停止。
