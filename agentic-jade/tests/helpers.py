import numpy as np

from agentic_jade.core.models import Elite, HyperParams, Problem, RunRecord


def problem(dim=3, half=10.0, name="p", family=""):
    return Problem(name, np.full(dim, -half), np.full(dim, half), family=family)


def run_record(elites, *, name="p", family="", best=None, created_at="", dim=3, half=10.0):
    elites = [Elite(list(map(float, x)), float(f)) for x, f in elites]
    return RunRecord(
        problem=name, family=family, lower=[-half] * dim, upper=[half] * dim, budget=100, evals=100, seed=1,
        status="finished", best_fitness=elites[0].fitness if best is None else best,
        params=HyperParams(30), learned_mu_cr=0.7, learned_mu_f=0.6, warm_started=0, elites=elites,
        decisions=[], created_at=created_at)


class MemoryHistory:
    def __init__(self, records=()):
        self.records = list(records)

    def runs(self, dim, problem, family):
        return list(self.records)

    def save(self, record):
        self.records.append(record)
        return len(self.records)
