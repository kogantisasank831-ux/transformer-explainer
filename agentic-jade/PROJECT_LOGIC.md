# Project logic: agentic-jade

Owner: Sasank. Last reviewed: 2026-12-24. Rule text lives in `business_rules/`; this file only tracks status.

## Gates

| Gate | Outcome | Evidence and limits |
|---|---|---|
| `G0_CONTEXT_BOUNDARY` | PASS | New component; nothing else in the repository changes |
| `G1_SRS_LOGIC` | CONDITIONAL | Permitted slice: local library and CLI, as requested on 2026-12-24. Rules marked `proposed` await the owner. Q-002 to Q-004 are open |
| `G2_ARCHITECTURE_CONTRACTS` | CONDITIONAL | Same slice: `contracts/`, `decisions/` |
| `G3_PLAN_TEST_STRATEGY` | CONDITIONAL | Same slice: unit, contract (real SDK, fake network), integration, comparison with the paper, benchmark |
| `G4_IMPLEMENT_LOCAL` | CONDITIONAL | Local tests pass; no call to a real language model yet |
| `G5_EXACT_CANDIDATE` to `G7_OPERATE_LEARN` | BLOCKED | Not released |

## Capabilities

| ID | Capability | Acceptance | Implementation | Verification | Code | Change impact |
|---|---|---|---|---|---|---|
| BR-JADE-001..006 | JADE search | 001-003 accepted, rest proposed | implemented | locally_verified, matches the paper | `core/jade.py`, `adapters/evaluation.py` | Rerun the paper comparison |
| BR-ADV-001..005 | LLM and rule advisors | 001 and 005 accepted, rest proposed | implemented | locally_verified with a fake network and a local server | `core/advisors.py`, `core/limits.py`, `adapters/{llm,claude,openai}_advisor.py` | Update `contracts/llm_advisor.md` and the ranges in the prompt |
| BR-WARM-001..006 | Initial population from current settings and previous runs | 002, 005 and 006 accepted, rest proposed | implemented | locally_verified, benchmarked except 006 | `core/warm_start.py` | Rerun `agentic-jade bench` |
| BR-STOP-001..004 | Stop rule, minimize or maximize | 001, 002 and 004 accepted, 003 proposed | implemented | locally_verified | `core/optimizer.py`, `core/jade.py` | Rerun `examples/plant_daily.py` |
| BR-HIST-001..002 | Run history | 001 accepted, 002 proposed | implemented | locally_verified | `adapters/sqlite_history.py` | Old files must stay readable |
