"""Run the user's objective for a whole population, one candidate at a time or in several processes."""

from __future__ import annotations

import math
import pickle
from collections.abc import Callable, Iterator
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from functools import partial
from typing import Any

import numpy as np

from agentic_jade.common.errors import InvalidProblem, SimulationFailed
from agentic_jade.core.models import Array, BatchObjective


@contextmanager
def population_objective(objective: Callable[..., Any], workers: int = 1, *,
                         maximize: bool = False) -> Iterator[BatchObjective]:
    """Turn an objective for one candidate into one for a population (BR-JADE-005, BR-JADE-006).

    Separate processes also keep simulators apart that cannot run twice in one process, such as many DLLs.
    """
    if workers < 1:
        raise InvalidProblem("at least one worker is needed")
    one = partial(_evaluate, objective, -1.0 if maximize else 1.0)
    if workers == 1:
        yield lambda population: np.array([one(x) for x in population])
        return
    try:  # a function that cannot be sent to a process would otherwise block the pool
        pickle.dumps(one)
    except (pickle.PicklingError, AttributeError, TypeError) as error:
        raise InvalidProblem("with several workers the objective must be a function at the top level of a module, "
                             f"not a lambda or an inner function ({error})") from error
    pool = ProcessPoolExecutor(workers)
    try:
        yield lambda population: np.array(list(pool.map(one, population)))
    finally:
        pool.shutdown(cancel_futures=True)


def _evaluate(objective: Callable[..., Any], sign: float, x: Array) -> float:
    try:
        return sign * float(objective(x))
    except SimulationFailed:
        return math.inf
