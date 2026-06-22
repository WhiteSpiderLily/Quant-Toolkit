# AI Quant Toolkit

## Introduction

AI Quant Toolkit (AIQT) adds quantitative research tools to Claude Code. It combines agent plugins, a Python calculation library, and data adapters for signal research, strategy testing, and portfolio analysis.

AIQT is built for researchers and developers who want to investigate quantitative ideas with traceable calculations and saved evidence. It does not provide buy or sell recommendations, price targets, live trading instructions, or return guarantees.

## How it works

Claude Code uses AIQT agent bundles to handle research tasks. There is no required sequence: the host agent chooses the relevant skills and tools for the question at hand.

Python primitives perform calculations with explicit inputs and definitions. Data adapters isolate provider-specific formats and behavior from the research layer.

Each agent bundle includes an Executor and a Reviewer. The Executor performs the analysis and saves its inputs, scripts, metrics, charts, and logs as artifacts. The Reviewer checks the draft against those artifacts before Claude Code writes the final response.

The main output is a Markdown research report with references to its supporting files. Missing data, weak signals, failed strategies, and unresolved risks are reported as results rather than hidden or reframed as success.

## Installation

Install AIQT with its standard data-source dependencies:

```bash
python -m pip install -e ".[data]"
```

Available agent bundles:

- `signal-researcher`
- `strategy-builder`
- `portfolio-manager`

Install all bundles for the current user:

```bash
python -m ai_quant_toolkit install --platform claude-code --bundle signal-researcher --scope user
python -m ai_quant_toolkit install --platform claude-code --bundle strategy-builder --scope user
python -m ai_quant_toolkit install --platform claude-code --bundle portfolio-manager --scope user
```

Install all bundles in the current project:

```bash
python -m ai_quant_toolkit install --platform claude-code --bundle signal-researcher --scope project
python -m ai_quant_toolkit install --platform claude-code --bundle strategy-builder --scope project
python -m ai_quant_toolkit install --platform claude-code --bundle portfolio-manager --scope project
```

Configure a Tushare token:

```bash
python -m ai_quant_toolkit install --platform claude-code --bundle data-source --tushare-token YOUR_TOKEN
```

Check the runtime and installed bundles:

```bash
python -m ai_quant_toolkit doctor --json
```

An installed bundle has `platforms.claude-code.bundles.<bundle>.status` set to `installed`.

Uninstall a user-level bundle:

```bash
python -m ai_quant_toolkit uninstall --platform claude-code --bundle signal-researcher --scope user
```

Uninstall a project-level bundle:

```bash
python -m ai_quant_toolkit uninstall --platform claude-code --bundle signal-researcher --scope project
```

The equivalent Claude Code command is:

```bash
claude plugin uninstall aiqt-signal-researcher -s user
```

Run the doctor command again after uninstalling:

```bash
python -m ai_quant_toolkit doctor --json
```

## How to use

Choose the bundle that matches the research task. The bundles are independent and do not need to run in a fixed order.

### `signal-researcher`

Tests whether a signal has measurable value and whether that result is stable. It checks IC and rank IC, quantile returns, data provenance, sample limitations, and leakage risk.

Example:

> Test whether this factor has stable cross-sectional predictive power. Check IC, rank IC, quantile returns, and possible look-ahead leakage.

### `strategy-builder`

Builds or reviews strategy and backtest code. It examines timing assumptions, benchmarks, transaction costs, turnover, drawdown, trade count, and robustness.

Example:

> Backtest this strategy against the supplied benchmark. Include transaction costs and report turnover, drawdown, trade count, and fragile assumptions.

### `portfolio-manager`

Checks an existing portfolio for concentration, exposure, correlation, and explicit constraint conflicts. It works from holdings, weights, group mappings, returns, and constraints supplied by the user.

Example:

> Check this portfolio for position concentration, industry exposure, highly correlated holdings, and violations of the supplied constraints.
