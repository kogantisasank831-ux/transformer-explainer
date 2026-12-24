import numpy as np

from agentic_jade.core.models import HyperParams, Point, Problem, RunRecord


def problem(dim=3, half=10.0, name="p", family="", day=""):
    return Problem(name, np.full(dim, -half), np.full(dim, half), family=family, day=day)


def run_record(elites, *, name="p", family="", best=None, created_at="", dim=3, half=10.0, day=""):
    points = [Point(list(map(float, x)), float(f)) for x, f in elites]
    return RunRecord(
        problem=name, family=family, lower=[-half] * dim, upper=[half] * dim, budget=100, evals=100, seed=1,
        status="finished", best_fitness=points[0].fitness if best is None else best,
        params=HyperParams(30), learned_mu_cr=0.7, learned_mu_f=0.6, warm_started=0, population=points,
        decisions=[], created_at=created_at, day=day)


class MemoryHistory:
    def __init__(self, records=()):
        self.records = list(records)

    def runs(self, problem):
        return list(self.records)

    def save(self, record):
        self.records.append(record)
        return len(self.records)
