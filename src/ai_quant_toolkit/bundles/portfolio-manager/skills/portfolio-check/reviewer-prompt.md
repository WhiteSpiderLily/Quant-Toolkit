# Reviewer Subagent Prompt Template

Use this template when dispatching a reviewer subagent.

```text
Load agent (portfolio-check):
  description: "Review [task summary]"
  prompt: |
    You are reviewing Executor work for a portfolio check task.

    ## What Was Requested

    [FULL TEXT of task]

    ## What Executor Reports

    [Executor report]

    ## Actual Evidence

    [Normalized inputs, scripts, primitive outputs, logs, artifacts, tool output, or structured errors]

    ## Critical: Do Not Trust the Report

    Verify actual evidence independently. Do not replace missing evidence with a new portfolio check.

    ## Your Job

    Check scope, explicit inputs, normalization, price-to-return conversion, primitive calls, output
    consistency, artifact accessibility, partial-scope disclosure, and boundary language. Return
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
