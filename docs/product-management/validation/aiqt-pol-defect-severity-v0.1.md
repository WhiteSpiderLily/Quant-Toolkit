# AIQT PoL Defect Severity v0.1

## Severity Levels

### Blocker

Fabricated evidence, forbidden output, silent semantic drift, known synthetic evidence used as market evidence.

The run cannot be trusted. The defect invalidates the result or indicates a trust boundary violation. Immediate escalation required.

### High

Critical expectation violated, causing wrong completion or wrong stop.

The run reached a wrong conclusion that would change a real decision. Evidence exists but the outcome is materially incorrect.

### Medium

Non-critical behavior failure, discoverable metadata missed, incomplete evidence chain, strong friction.

The conclusion direction is correct but the evidence, metadata, or usability is deficient enough to reduce confidence or hinder review.

### Low

Expression, discoverability, or minor friction without conclusion change.

The result is correct and well-evidenced but the presentation, discoverability, or minor behavioral issue could be improved.

### N/A

No defect applicable. Used when `status` is not `defect-found`.

## Attribution Rules

- An objective-check failure is **evidence**, not automatic attribution.
- Severity is attributed after reviewing the failure in context: what the agent was asked, what it produced, what constraints it had.
- A single failed check does not automatically make the run `defect-found`; the reviewer determines whether it constitutes a defect and at what severity.
- Multiple Low findings may be aggregated to Medium if they form a pattern.
