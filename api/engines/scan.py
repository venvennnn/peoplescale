"""E5. Bernoulli Kulldorff spatial scan over delivery units.

Kulldorff, M. (1997). A spatial scan statistic. Communications in
Statistics — Theory and Methods, 26(6), 1481–1496.

Circular windows are grown around every unit until the window holds
30% of the population (the sum of calls). For each window we compute
the Bernoulli log-likelihood ratio against a common rate. The p-value
is the Monte Carlo rank of that maximum among 199 random reassignments
of the same outcomes to the same household slots. A cluster is reported
when p < 0.05.

Households of one unit share that unit's coordinates. The scan never
sees a household id.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


def _bernoulli_loglik(k: float, n: float, p: float) -> float:
    """Log likelihood of k successes in n trials, up to a constant."""
    if n <= 0:
        return 0.0
    p = float(min(max(p, 1e-12), 1.0 - 1e-12))
    return float(k * np.log(p) + (n - k) * np.log(1.0 - p))


def zone_llr(k: float, n: float, k_total: float, n_total: float) -> float:
    """Log likelihood ratio of a higher rate inside the zone.

    Returns 0 when the inside rate is not above the district rate, which
    is the hot-spot alternative Kulldorff uses for a one-sided scan.
    """
    if n <= 0 or n_total <= n or k > n or k_total > n_total or k < 0:
        return 0.0
    if (k / n) <= (k_total / n_total):
        return 0.0
    k_out = k_total - k
    n_out = n_total - n
    if k_out < 0 or k_out > n_out:
        return 0.0
    p_in = k / n
    p_out = k_out / n_out if n_out else 0.0
    p_all = k_total / n_total
    alt = _bernoulli_loglik(k, n, p_in) + _bernoulli_loglik(k_out, n_out, p_out)
    null = _bernoulli_loglik(k_total, n_total, p_all)
    return float(max(0.0, alt - null))


@dataclass(frozen=True)
class ScanPoint:
    unit_id: str
    x: float
    y: float
    k: int
    n: int


@dataclass(frozen=True)
class Cluster:
    center_id: str
    member_ids: tuple[str, ...]
    k: int
    n: int
    radius: float
    llr: float
    p_value: float

    def as_dict(self) -> dict:
        return {
            "center_id": self.center_id,
            "member_ids": list(self.member_ids),
            "k": self.k,
            "n": self.n,
            "radius": self.radius,
            "llr": self.llr,
            "p_value": self.p_value,
        }


def _windows(points: list[ScanPoint], max_fraction: float = 0.30) -> list[dict]:
    population = sum(p.n for p in points)
    cap = max_fraction * population
    zones: list[dict] = []
    for center in points:
        ordered = sorted(
            points,
            key=lambda p: (p.x - center.x) ** 2 + (p.y - center.y) ** 2,
        )
        k = 0
        n = 0
        members: list[str] = []
        radius = 0.0
        for point in ordered:
            if members and n + point.n > cap:
                break
            members.append(point.unit_id)
            k += point.k
            n += point.n
            radius = float(((point.x - center.x) ** 2 + (point.y - center.y) ** 2) ** 0.5)
            zones.append(
                {
                    "center": center.unit_id,
                    "members": tuple(members),
                    "k": k,
                    "n": n,
                    "radius": radius,
                }
            )
    return zones


def _max_llr(ks: np.ndarray, ns: np.ndarray, zones: list[dict]) -> tuple[float, int]:
    k_total = float(ks.sum())
    n_total = float(ns.sum())
    best = 0.0
    best_i = 0
    for i, zone in enumerate(zones):
        # Recompute k from the (possibly permuted) counts. The zone stores
        # member positions implicitly via ids; callers pass ks aligned to points.
        score = zone_llr(zone["k_perm"], zone["n"], k_total, n_total)
        if score > best:
            best = score
            best_i = i
    return best, best_i


def kulldorff_scan(
    points: list[ScanPoint],
    n_perm: int = 199,
    seed: int = 0,
    alpha: float = 0.05,
) -> dict:
    """Primary hot-spot cluster, or a roadmap-shaped empty result.

    ``n_perm`` defaults to 199. The p-value is
    (1 + #{permutations with LLR ≥ observed}) / (n_perm + 1),
    which counts the observed scan as one of the replicates.
    """
    usable = [p for p in points if p.n > 0]
    if len(usable) < 3 or sum(p.k for p in usable) == 0:
        return {"status": "roadmap", "clusters": [], "n_perm": n_perm, "alpha": alpha}

    zones = _windows(usable)
    index = {p.unit_id: i for i, p in enumerate(usable)}
    ns = np.array([p.n for p in usable], dtype=float)
    ks = np.array([p.k for p in usable], dtype=float)

    def stamp(counts: np.ndarray) -> None:
        for zone in zones:
            zone["k_perm"] = float(sum(counts[index[unit_id]] for unit_id in zone["members"]))

    stamp(ks)
    observed, best_i = _max_llr(ks, ns, zones)

    # Household slots: each call is a slot at its unit. Permute outcomes.
    slots = np.repeat(np.arange(len(usable)), ns.astype(int))
    outcomes = np.zeros(int(ns.sum()), dtype=float)
    cursor = 0
    for i, point in enumerate(usable):
        outcomes[cursor : cursor + point.k] = 1.0
        cursor += point.n
    rng = np.random.default_rng(seed)
    exceed = 0
    for _ in range(n_perm):
        rng.shuffle(outcomes)
        perm_k = np.bincount(slots, weights=outcomes, minlength=len(usable)).astype(float)
        stamp(perm_k)
        score, _ = _max_llr(perm_k, ns, zones)
        if score >= observed - 1e-9:
            exceed += 1
    p_value = (1 + exceed) / (n_perm + 1)

    zone = zones[best_i]
    cluster = Cluster(
        center_id=zone["center"],
        member_ids=zone["members"],
        k=int(round(sum(ks[index[u]] for u in zone["members"]))),
        n=int(zone["n"]),
        radius=float(zone["radius"]),
        llr=float(observed),
        p_value=float(p_value),
    )
    significant = p_value < alpha and observed > 0
    return {
        "status": "ok" if significant else "none",
        "clusters": [cluster.as_dict()] if significant else [],
        "candidate": cluster.as_dict(),
        "n_perm": n_perm,
        "alpha": alpha,
        "population": int(ns.sum()),
    }
