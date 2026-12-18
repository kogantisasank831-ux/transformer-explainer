---
name: log-decision
description: Record a significant technical or business decision as a dated record and update the decision log, or change a past decision's status. Use whenever a choice is made, accepted, rejected or superseded.
---

- New: `python skills/tools/log_decision.py new --dir <service>/decisions --title "<one line>" [--status accepted] [--supersedes D-YYYYMMDD-NN]`
- Change status: `python skills/tools/log_decision.py status --dir <service>/decisions D-YYYYMMDD-NN accepted|rejected|superseded [--by D-...]`
- Then fill the created file's Context, Options, Decision and Consequences in a few lines each. Record who decided; never mark `accepted` without the user's approval.
- For the skills repository itself, use `--dir docs/decisions`.
- To review history, read `decisions/DECISION_LOG.md` (one line per decision), not every record.
