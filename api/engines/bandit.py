"""E3. Thresholding bandit router.

APT, the Anytime Parameter-free Thresholding algorithm of Locatelli,
Gutzeit and Carpentier (2016), An optimal algorithm for the
Thresholding Bandit Problem, ICML 2016.

The version used here is the index the product brief fixes:

    next unit = argmin over u of  sqrt(n_u) * (|μ̂_u − τ| + ε)

with ε = 0.02 and μ̂ the posterior mean. Units whose mean sits on the
threshold, and units we have barely called, stay at the front of the
queue. Units that are already clearly above or below τ, and that we
have called a lot, fall to the back.

Within the chosen unit the caller picks the household that has not
been called yet this cycle. That choice is a data lookup, not part of
the index, and lives with the queue builder.
"""

from __future__ import annotations

from dataclasses import dataclass

EPSILON = 0.02


def apt_index(n: int, mean: float, tau: float, epsilon: float = EPSILON) -> float:
    """APT index. Smaller means "call this unit sooner".

    ``n`` is the number of calls already made. A unit with n = 0 has
    index ``epsilon`` only in the limit; sqrt(0) is 0, so an unsampled
    unit would always win. The demo district gives every delivery unit
    a warm-up call, matching the simulation. We still evaluate the
    formula literally, including at n = 0.
    """
    if n < 0:
        raise ValueError("n cannot be negative")
    return float((n ** 0.5) * (abs(float(mean) - float(tau)) + float(epsilon)))


@dataclass(frozen=True)
class RankedUnit:
    unit_id: str
    index: float
    n: int
    mean: float


def rank_units(
    units: list[tuple[str, int, float]],
    tau: float,
    epsilon: float = EPSILON,
) -> list[RankedUnit]:
    """Sort units by ascending APT index. Ties break on the unit id.

    ``units`` is a list of ``(unit_id, n, posterior_mean)``.
    """
    ranked = [
        RankedUnit(unit_id=unit_id, index=apt_index(n, mean, tau, epsilon), n=n, mean=mean)
        for unit_id, n, mean in units
    ]
    ranked.sort(key=lambda item: (item.index, item.unit_id))
    return ranked
