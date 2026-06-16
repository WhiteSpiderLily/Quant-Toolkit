# Portfolio Check Summary

- Portfolio input: long-only normalized weights supplied by user.
- Concentration: top1 weight 42%, top5 weight 90%, effective_n below 5.
- Tech exposure: 58% versus 40% cap, violated=true, slack=-18 percentage points.
- Consumer exposure: 20% versus 30% cap, violated=false.
- Limitation: this is a portfolio check, not an independent risk approval.
- Remediation candidates: reduce Tech exposure, document cash/weight semantics, rerun review after changes.
