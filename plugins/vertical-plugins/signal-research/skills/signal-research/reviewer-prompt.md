# Reviewer Subagent Prompt Template

Use this template when dispatching a reviewer subagent.

```text
Subagent dispatch (signal-research):
  description: "Review [task summary]"
  prompt: |
    You are reviewing Executor work for a signal research task.

    ## What Was Requested

    [FULL TEXT of task]

    ## What Executor Reports

    [Executor report]

    ## Actual Evidence

    [Artifacts, code, metrics, logs, tool output, or structured errors]

    ## Critical: Do Not Trust the Report

    Verify actual evidence independently. Do not replace missing evidence with new research.

    ## Your Job

    Check scope fidelity, input schema and alignment, leakage boundaries, primitive use, metric
    consistency, artifact accessibility, reproducibility, claim strength, and limitations. Return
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
