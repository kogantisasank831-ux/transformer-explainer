"""A made-up chemical plant to optimize: slow to simulate, 12 settings, and different every day.

A gas A is oxidized to the product B in three cooled catalyst beds. B can react on to waste C, and so can A.
B is separated, and the remaining gas goes back to the reactor, less a purge. The reactions release much heat, so a
bed that runs a little too hot runs away. Every evaluation integrates the three beds step by step and repeats that
until the recycle stream stops changing, which takes most of the time.

The constants are plausible but invented; this is a test problem, not a model of a real plant.

    agentic-jade run plant:cost --pass-day --workers 4 --improvement 0
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date

from agentic_jade.common.errors import SimulationFailed

GAS = 8.314  # J/mol/K
T_REF = 640.0  # K, where the rate constants below apply
CATALYST = 2000.0  # kg per bed
STEPS = 150  # integration steps per bed
RUNAWAY = 850.0  # K, the simulation stops here
HOT_SPOT_LIMIT = 720.0  # K, allowed for the catalyst
PURITY_LIMIT = 0.97

# Name, lower and upper bound of every setting.
SETTINGS = [
    ("inlet temperature bed 1, K", 560.0, 700.0),
    ("inlet temperature bed 2, K", 560.0, 700.0),
    ("inlet temperature bed 3, K", 560.0, 700.0),
    ("coolant temperature bed 1, K", 560.0, 700.0),
    ("coolant temperature bed 2, K", 560.0, 700.0),
    ("coolant temperature bed 3, K", 560.0, 700.0),
    ("share of fresh feed to bed 2", 0.0, 0.5),
    ("share of fresh feed to bed 3", 0.0, 0.5),
    ("fresh feed, mol/s", 10.0, 80.0),
    ("purge share of the recycle", 0.02, 0.6),
    ("pressure, bar", 2.0, 12.0),
    ("separator reflux", 0.5, 6.0),
]
LOWER = [low for _, low, _ in SETTINGS]
UPPER = [high for _, _, high in SETTINGS]


@dataclass(frozen=True)
class Day:
    """What changes from day to day. Neighbouring days are alike."""

    activity: float  # of the catalyst, which ages and is replaced twice a year
    feed_purity: float  # share of A in the fresh feed
    product_price: float  # per mol of B
    energy_price: float  # relative


def conditions(day: str) -> Day:
    n = date.fromisoformat(day).toordinal()
    season = 2 * math.pi * n / 365.25
    return Day(
        activity=1.15 * math.exp(-(n % 182) / 450),
        feed_purity=0.45 + 0.05 * math.sin(2 * math.pi * n / 23),
        product_price=0.12 + 0.01 * math.sin(2 * math.pi * n / 41),
        energy_price=1.0 + 0.3 * math.cos(season),
    )


def cost(x, day: str = "2026-12-24") -> float:
    """Loss per hour: the negative profit plus penalties for a hot catalyst and an impure product."""
    result = simulate(x, day)
    return (-result["profit"] + 50 * max(0.0, result["hot_spot"] - HOT_SPOT_LIMIT)
            + 2e5 * max(0.0, PURITY_LIMIT - result["purity"]))


def simulate(x, day: str) -> dict[str, float]:
    x = [float(v) for v in x]
    today = conditions(day)
    inlet, coolant = x[0:3], x[3:6]
    to_2, to_3, feed, purge, pressure, reflux = x[6:]
    fresh_a, fresh_n = feed * today.feed_purity, feed * (1 - today.feed_purity)
    shares = [1 - to_2 - to_3, to_2, to_3]

    recycle = [0.0, 0.0, 0.0, 2 * feed]  # A, B, C and inert gas, mol/s; a first guess
    recovered = 1 - math.exp(-1.2 * reflux)
    slip = 0.25 * math.exp(-0.8 * reflux)  # share of the waste that ends up in the product
    for _ in range(200):
        flows, hottest = list(recycle), 0.0
        for share, t_in, t_cool in zip(shares, inlet, coolant):
            flows[0] += share * fresh_a
            flows[3] += share * fresh_n
            flows, peak = _bed(flows, t_in, t_cool, pressure, today.activity)
            hottest = max(hottest, peak)
        a, b, c, inert = flows
        left = [a, b * (1 - recovered), c * 0.1, inert]
        new = [(1 - purge) * v for v in left]
        change = max(abs(p - q) for p, q in zip(new, recycle))
        recycle = [0.3 * q + 0.7 * p for p, q in zip(new, recycle)]
        if change < 1e-6 * feed:
            break
    else:
        raise SimulationFailed("the recycle did not converge")

    product = b * recovered
    waste = c * 0.9
    total = sum(flows)
    energy = today.energy_price * (0.0009 * total * reflux + 0.0035 * sum(recycle) * math.log(pressure / 1.5)
                                   + 0.002 * feed * math.log(pressure))
    profit = 3600 * (today.product_price * product - 0.04 * fresh_a - 0.01 * waste - energy)
    return {"profit": profit, "hot_spot": hottest, "purity": product / (product + slip * c + 1e-12),
            "product": product, "conversion": 1 - purge * a / fresh_a}


def _bed(flows: list[float], t: float, t_cool: float, pressure: float, activity: float) -> tuple[list[float], float]:
    """Integrate one bed along its length with the classical Runge-Kutta method."""
    a, b, c, inert = flows
    h, peak = CATALYST / STEPS, t
    exp = math.exp

    def slopes(a: float, b: float, c: float, t: float) -> tuple[float, float, float, float]:
        if not 300.0 < t < RUNAWAY:
            raise SimulationFailed("a bed ran away")
        total = a + b + c + inert
        u = (1 / T_REF - 1 / t) / GAS
        p = activity * pressure / total
        r1 = 0.0050 * exp(90e3 * u) * p * a  # A to B
        r2 = 0.0011 * exp(125e3 * u) * p * b  # B to C
        r3 = 0.0004 * exp(110e3 * u) * p * a  # A to C
        heat = 120e3 * r1 + 250e3 * r2 + 370e3 * r3 - 25.0 * (t - t_cool)
        return -r1 - r3, r1 - r2, r2 + r3, heat / (35.0 * total)

    for _ in range(STEPS):
        a1, b1, c1, t1 = slopes(a, b, c, t)
        a2, b2, c2, t2 = slopes(a + h / 2 * a1, b + h / 2 * b1, c + h / 2 * c1, t + h / 2 * t1)
        a3, b3, c3, t3 = slopes(a + h / 2 * a2, b + h / 2 * b2, c + h / 2 * c2, t + h / 2 * t2)
        a4, b4, c4, t4 = slopes(a + h * a3, b + h * b3, c + h * c3, t + h * t3)
        a += h / 6 * (a1 + 2 * a2 + 2 * a3 + a4)
        b += h / 6 * (b1 + 2 * b2 + 2 * b3 + b4)
        c += h / 6 * (c1 + 2 * c2 + 2 * c3 + c4)
        t += h / 6 * (t1 + 2 * t2 + 2 * t3 + t4)
        peak = max(peak, t)
    return [a, b, c, inert], peak
