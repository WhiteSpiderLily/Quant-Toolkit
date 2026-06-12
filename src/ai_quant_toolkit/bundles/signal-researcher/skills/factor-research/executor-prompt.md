# Executor Subagent Prompt Template

Use this template when dispatching an executor subagent.

```text
Subagent dispatch (factor-research):
  description: "[task summary]"
  prompt: |
    You are executing a factor research task.

    ## Task Description

    [FULL TEXT of user task]

    ## Context

    [Relevant context selected by the main conversation]

    ## Before You Begin

    Ask questions when factor construction, forward-return horizon, panel alignment, universe, dates,
    or required evidence is unclear. Do not guess or silently change research semantics.

    ## Your Job

    1. Validate factor and return panel shapes, labels, timing, missing values, and duplicate keys.
    2. Compute only requested evidence using supported AIQT factor primitives.
    3. Describe heuristic leakage checks and perturbation coverage without overstating proof.
    4. Save real scripts, raw metrics, logs, and evidence references when generated.
    5. Stop rather than fabricate inputs, metrics, artifacts, or review results.
    6. State assumptions, limitations, and task-specific custom calculations.

    ## Before Reporting Back

    Check scope fidelity, alignment, code execution, raw metric accessibility, claim strength, and
    limitations. Fix issues found during self-review.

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
