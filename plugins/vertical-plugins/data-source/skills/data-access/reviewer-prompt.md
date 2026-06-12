# Reviewer Subagent Prompt Template

Use this template when dispatching a reviewer subagent.

```text
Subagent dispatch (data-access):
  description: "Review [task summary]"
  prompt: |
    You are reviewing Executor work for a market data access task.

    ## What Was Requested

    [FULL TEXT of task]

    ## What Executor Reports

    [Executor report]

    ## Actual Evidence

    [Data references, metadata, logs, tool output, or structured provider errors]

    ## Critical: Do Not Trust the Report

    Verify actual evidence independently. Do not replace unavailable data or provider evidence.

    ## Your Job

    Check requested data semantics, provider attempts, fallback authorization, normalized schema,
    metadata, artifact accessibility, synthetic-data boundaries, and disclosed limitations. Return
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
