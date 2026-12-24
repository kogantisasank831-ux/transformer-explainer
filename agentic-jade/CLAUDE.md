# agentic-jade: agent entry point

Layout and rules: `docs/SERVICE_LAYOUT.md` in the skills repository (core / common / adapters / entrypoints; business_rules; context; contracts; decisions).

Read in this order and stop when you have enough:
1. `WORK_PROGRESS.md`
2. Rows of `PROJECT_LOGIC.md` for the IDs in flight (grep, not the whole file)
3. The `business_rules/` and `contracts/` files those IDs point to
4. `context/` and `decisions/` only when a reason is unclear or a decision changes

Pick skills from `skills/INDEX.md`; load one SKILL.md at a time.
Log every significant choice: `python skills/tools/log_decision.py new --dir decisions --title "..."`.
Checks: `ruff check . && mypy && python -m pytest`.
Business logic goes in `src/agentic_jade/core/` only; all I/O goes in `adapters/`.
