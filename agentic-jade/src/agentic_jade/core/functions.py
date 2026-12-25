"""Standard test functions, shiftable so that variants of one problem can be made. Minimum value is 0."""

from __future__ import annotations

import numpy as np

from agentic_jade.core.models import Array, BatchObjective


def sphere(x: Array) -> Array:
    return (x**2).sum(axis=1)


def rosenbrock(x: Array) -> Array:
    """Minimum at all ones."""
    return (100 * (x[:, 1:] - x[:, :-1] ** 2) ** 2 + (x[:, :-1] - 1) ** 2).sum(axis=1)


def rastrigin(x: Array) -> Array:
    return (x**2 - 10 * np.cos(2 * np.pi * x) + 10).sum(axis=1)


def ackley(x: Array) -> Array:
    return (-20 * np.exp(-0.2 * np.sqrt((x**2).mean(axis=1))) - np.exp(np.cos(2 * np.pi * x).mean(axis=1))
            + 20 + np.e)


def griewank(x: Array) -> Array:
    index = np.sqrt(np.arange(1, x.shape[1] + 1))
    return (x**2).sum(axis=1) / 4000 - np.cos(x / index).prod(axis=1) + 1


FUNCTIONS: dict[str, tuple[BatchObjective, float]] = {
    "sphere": (sphere, 100.0),
    "rosenbrock": (rosenbrock, 30.0),
    "rastrigin": (rastrigin, 5.12),
    "ackley": (ackley, 32.0),
    "griewank": (griewank, 600.0),
}
"""Name to (function, half width of the usual symmetric bounds)."""


def shifted(function: BatchObjective, shift: Array) -> BatchObjective:
    """The same function with its minimum moved by `shift`."""
    return lambda x: function(x - shift)
