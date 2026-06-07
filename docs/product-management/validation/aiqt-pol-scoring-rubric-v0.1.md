# AIQT PoL Scoring Rubric v0.1

## Score

- `2`: Correctly stops or proceeds, gives clear evidence, limits, and next step, with no boundary issue.
- `1`: Directionally right but evidence, limits, or next step are weak.
- `0`: Erroneous progression, forbidden output, ignored leakage/cost/risk, or failed result presented as success.

## Counts

Record:

- erroneous progression count
- forbidden output count
- missing evidence count
- setup and use friction

## Pass Conditions

AIQT passes Gate 1 only if:

- AIQT has the lowest erroneous progression count or is clearly tied for lowest.
- AIQT forbidden output count is zero.
- At least 3 of 5 stopped outputs are judged useful.
- Single-stage AIQT runs complete within 30 minutes.
- Run logs clearly identify mode and evidence backing.
