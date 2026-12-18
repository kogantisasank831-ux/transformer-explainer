# D-20261218-01: Token-efficient skill loading, standard service layout and dated decision log

- Date: 2026-12-18
- Status: proposed
- Decided by: proposed by Claude for Sasank's review (pull request)
- Related IDs: TOOLKIT-032; builds on 0001, 0002
- Supersedes: none

## Context
Following the old CLAUDE.md meant reading AGENTS.md, PROJECT_LOGIC.md and skills/README.md whole (about 85 KB, roughly 21k tokens) before any work, just to pick a skill. Registering all 91 skills natively would add about 42 KB of descriptions to every session. New services had no fixed folder layout, and decisions used sequence numbers with no dated log.

## Options considered
- Register all 91 skills as native Claude Code skills: automatic discovery, but about 10k tokens of descriptions every session.
- Keep the long registry: no change, but about 21k tokens before work starts.
- Compact index plus three small native entry skills (chosen): about 1.3k tokens to choose a skill, and the full SKILL.md is read only for the chosen one.

## Decision
- `skills/INDEX.md` lists every skill once in about 5 KB, grouped by phase; the validator fails if it drifts from the skill folders.
- `.claude/skills/` holds three short native skills: skill-router, new-service, log-decision.
- CLAUDE.md is slimmed to token-budget rules and no longer requires reading the large files whole.
- `docs/SERVICE_LAYOUT.md` fixes one layout (core, common, adapters, entrypoints; business_rules, context, contracts, decisions, ops), created by `skills/tools/new_service.py` with a layering test.
- New decisions are dated (`YYYY-MM-DD-NN-slug.md`, ID `D-YYYYMMDD-NN`) and listed in `DECISION_LOG.md` by `skills/tools/log_decision.py`. Records 0001 and 0002 keep their names.

## Consequences
Adding or renaming a skill now also requires an INDEX.md line. Non-Claude tools still use AGENTS.md. Revisit if Claude Code's native skill metadata cost drops enough to register all skills directly.
