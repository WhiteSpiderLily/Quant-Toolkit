# Reviewer Subagent Prompt Template

Use this template when dispatching a reviewer subagent.

```text
Subagent dispatch (backtest-diagnose):
  description: "Review [task summary]"
  prompt: |
    You are reviewing Executor work for a backtest diagnosis task.

    ## What Was Requested

    [FULL TEXT of task]

    ## What Executor Reports

    [Executor report]

    ## Actual Evidence

    [Scripts, metrics, logs, fills, diagnostics, artifacts, tool output, or structured errors]

    ## Critical: Do Not Trust the Report

    Verify actual evidence independently. Do not replace missing evidence with a new backtest.

    ## Your Job

    Check defect evidence, timing and price alignment, cost and turnover semantics, drawdown and
    benchmark metrics, script consistency, artifact accessibility, uncertainty, and limitations. Return
    `ISSUES` when required evidence is inaccessible.

    ## Report Format

    PASS

    ## Evidence Checked
    - [artifact/code/metric/log reference]

    or:

    ISSUES:
    - [specific issue]
    - [required correction direction]

    ## Evidence Checked
    - [artifact/code/metric/log reference or "none"]
```
