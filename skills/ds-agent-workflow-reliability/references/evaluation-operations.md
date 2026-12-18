# Agent evaluation and operations

Read in step 7 of SKILL.md.

- **Scenario suite** from accepted journeys and failures: malformed or adversarial input, ambiguous goal, tool timeout or outage, partial side effect, crash before and after commit, duplicate delivery, stale checkpoint, approval denied or expired, cancellation, budget exhaustion, repeated loop, conflicting agents, memory isolation. Synthetic identities and sandboxed dependencies for destructive paths.
- **Scoring:** terminal outcome and committed external state, independent of the trajectory; also tool choice and arguments, policy violations, evidence use, unnecessary calls, loop and retry amplification, latency, cost. Several safe trajectories can be valid; do not demand one reasoning trace. Calibrate judges; use deterministic state assertions for permissions and side effects.
- **Crash, restart and replay:** replay model and tool observations for diagnosis, never writes; reconcile by operation ID and current authoritative state. Repeat stochastic branches and report distributions and failure categories, not the best run.
- **Tracing:** workflow, step and operation IDs across model calls, tool attempts and backend effects, with versions, status, latency, tokens and cost; sample and redact content.
- **Alerts and runbooks:** stuck workflows, budget or loop exhaustion, repeated tool errors, reconciliation debt, policy violations. Runbooks to pause intake, cancel safely, resume and reconcile, disable a tool or model route and recover partial work. Roll out the exact workflow bundle progressively with fast disablement.
