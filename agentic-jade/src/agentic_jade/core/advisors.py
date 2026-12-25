"""Who decides the hyperparameters. An LLM advisor lives in adapters/ and implements the same protocol."""

from __future__ import annotations

from typing import Protocol

from agentic_jade.common.errors import AdvisorError
from agentic_jade.core.limits import paper_population
from agentic_jade.core.models import (
    Decision,
    HyperParams,
    Problem,
    ReviewPlan,
    RunRecord,
    Snapshot,
    StartPlan,
    StopRule,
)

DEFAULT_SEED_FRACTION = 0.5
STALLED = 1e-6  # relative improvement over a segment below which the search counts as stalled
CONVERGED = 1e-3  # diversity below which the population counts as collapsed


class Advisor(Protocol):
    @property
    def source(self) -> str:
        """Who made the latest decision."""

    def plan_start(self, problem: Problem, stop: StopRule, runs: list[RunRecord]) -> StartPlan: ...

    def review(self, problem: Problem, snapshot: Snapshot, decisions: list[Decision]) -> ReviewPlan: ...


class PlainAdvisor:
    """The settings of the JADE paper, no memory, no changes during the run. The baseline."""

    source = "plain"

    def plan_start(self, problem: Problem, stop: StopRule, runs: list[RunRecord]) -> StartPlan:
        return StartPlan(HyperParams(paper_population(problem.dim)), 0.0, "Settings from the JADE paper.")

    def review(self, problem: Problem, snapshot: Snapshot, decisions: list[Decision]) -> ReviewPlan:
        return ReviewPlan("No change.")


class RuleAdvisor:
    """Fixed rules (BR-ADV-004). Works offline and takes over when the LLM cannot answer."""

    source = "rules"

    def plan_start(self, problem: Problem, stop: StopRule, runs: list[RunRecord]) -> StartPlan:
        # A short budget is better spent on more generations than on a large population.
        pop_size = min(paper_population(problem.dim), max(10, stop.budget // 100))
        if not runs and len(problem.current):
            return StartPlan(HyperParams(pop_size), DEFAULT_SEED_FRACTION,
                             "Half of the population starts from the current settings and points around them.")
        if not runs:
            return StartPlan(HyperParams(pop_size), 0.0, "No previous runs, so the paper's settings are used.")
        return StartPlan(
            HyperParams(pop_size), DEFAULT_SEED_FRACTION,
            f"Half of the population starts from the best points of {len(runs)} previous run(s).")

    def review(self, problem: Problem, snapshot: Snapshot, decisions: list[Decision]) -> ReviewPlan:
        gain = snapshot.segment_start_best - snapshot.best
        stalled = gain <= STALLED * abs(snapshot.segment_start_best)
        if stalled and snapshot.diversity < CONVERGED:
            return ReviewPlan("The population collapsed and stopped improving, so part of it restarts.",
                              mu_cr=0.5, mu_f=0.5, restart_fraction=0.5)
        return ReviewPlan("Still improving or still spread out, so nothing changes.")


class FallbackAdvisor:
    """Ask the first advisor; when it fails, use the second so that the run goes on (BR-ADV-003)."""

    def __init__(self, primary: Advisor, backup: Advisor) -> None:
        self._primary, self._backup = primary, backup
        self._gave_up: str | None = None
        self.source = primary.source

    def plan_start(self, problem: Problem, stop: StopRule, runs: list[RunRecord]) -> StartPlan:
        if self._gave_up is None:
            try:
                plan = self._primary.plan_start(problem, stop, runs)
                self.source = self._primary.source
                return plan
            except AdvisorError as error:
                self._note(error)
        return self._backup.plan_start(problem, stop, runs)

    def review(self, problem: Problem, snapshot: Snapshot, decisions: list[Decision]) -> ReviewPlan:
        if self._gave_up is None:
            try:
                plan = self._primary.review(problem, snapshot, decisions)
                self.source = self._primary.source
                return plan
            except AdvisorError as error:
                self._note(error)
        return self._backup.review(problem, snapshot, decisions)

    def _note(self, error: AdvisorError) -> None:
        self.source = f"{self._backup.source} ({self._primary.source} failed: {error})"
        if error.permanent:
            self._gave_up = str(error)
