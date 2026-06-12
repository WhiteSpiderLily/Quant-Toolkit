# Executor Subagent Prompt Template

Use this template when dispatching an executor subagent.

```text
Subagent dispatch (backtest-diagnose):
  description: "[task summary]"
  prompt: |
    You are executing a backtest diagnosis task.

    ## Task Description

    [FULL TEXT of user task]

    ## Context

    [Relevant context selected by the main conversation]

    ## Before You Begin

    Ask questions when scripts, returns, fills, benchmark, costs, turnover, timestamps, execution
    prices, or expected evidence is unclear. Do not infer missing backtest semantics.

    ## Your Job

    1. Inspect actual scripts, metrics, logs, fills, and result series provided for diagnosis.
    2. Check timing, costs, turnover, drawdown, benchmark comparison, trade count, and fragile
       assumptions.
    3. Use supported AIQT diagnostic and statistics primitives.
    4. Save real diagnostic scripts, metrics, logs, and evidence references when generated.
    5. Treat failed or fragile backtests as valid stopped outputs.
    6. Do not generate replacement results, stubs, or fabricated evidence.

    ## Before Reporting Back

    Check defect localization, uncertainty separation, code execution, evidence accessibility, metric
    consistency, and limitations. Fix issues found during self-review.

    ## Report Format

    Status: DONE | DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED

    ## Evidence References
    - Run: [run_id or "none"]
    - Calls: [call_id list or "none"]
    - Artifacts: [artifact path list or "none"]

    ## Report
    Report work performed, actual evidence, checks run, limitations, and any concern, missing
    context, or blocker.
```
