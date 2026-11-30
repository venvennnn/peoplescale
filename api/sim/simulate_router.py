"""APT versus uniform sampling on synthetic units.

200 units, true θ ~ Beta(2, 6), τ = 0.30, prior Beta(2, 6), one warm-up
call per unit, budgets 200…2000 by 200, seeds 0…29. Each policy is its
own `default_rng(seed)` stream: the warm-up (θ draw, then one Bernoulli
per unit via `rng.random() < θ`) is identical, and the policies diverge
on the calls after that.

Metric: share of units whose P(θ > τ) > 0.5 agrees with the truth θ > τ.

This RNG order reproduces the reference series. If you change it, the
headline has to change with the new numbers.

    uniform: 0.691, 0.710, 0.728, 0.735, 0.748, 0.760, 0.771, 0.785, 0.791, 0.793
    apt:     0.691, 0.732, 0.754, 0.772, 0.786, 0.802, 0.815, 0.825, 0.830, 0.837

APT at 1,200 calls (80.2%) beats uniform at 2,000 (79.3%): 40% fewer calls.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy.stats import beta as beta_dist

N_UNITS = 200
TAU = 0.30
PRIOR_A = 2.0
PRIOR_B = 6.0
EPSILON = 0.02
BUDGETS = list(range(200, 2001, 200))
RESULTS_PATH = Path(__file__).resolve().parent / "results.json"

REFERENCE = {
    "uniform": [0.691, 0.710, 0.728, 0.735, 0.748, 0.760, 0.771, 0.785, 0.791, 0.793],
    "apt": [0.691, 0.732, 0.754, 0.772, 0.786, 0.802, 0.815, 0.825, 0.830, 0.837],
}


def _accuracy(theta: np.ndarray, k: np.ndarray, n: np.ndarray) -> float:
    alpha = PRIOR_A + k
    beta = PRIOR_B + n - k
    p = beta_dist.sf(TAU, alpha, beta)
    return float(np.mean((p > 0.5) == (theta > TAU)))


def run_policy(seed: int, policy: str) -> list[float]:
    """Accuracy at each budget for one seed and one policy."""
    rng = np.random.default_rng(seed)
    theta = rng.beta(PRIOR_A, PRIOR_B, size=N_UNITS)
    k = (rng.random(N_UNITS) < theta).astype(float)
    n = np.ones(N_UNITS)
    scores = {200: _accuracy(theta, k, n)}
    for t in range(201, BUDGETS[-1] + 1):
        if policy == "uniform":
            i = int(rng.integers(0, N_UNITS))
        elif policy == "apt":
            mu = (PRIOR_A + k) / (PRIOR_A + PRIOR_B + n)
            index = np.sqrt(n) * (np.abs(mu - TAU) + EPSILON)
            i = int(np.argmin(index))
        else:
            raise ValueError(policy)
        k[i] += float(rng.random() < theta[i])
        n[i] += 1.0
        if t % 200 == 0:
            scores[t] = _accuracy(theta, k, n)
    return [scores[b] for b in BUDGETS]


def summarise(seeds: range | list[int]) -> dict:
    uniform = np.array([run_policy(s, "uniform") for s in seeds])
    apt = np.array([run_policy(s, "apt") for s in seeds])
    uniform_mean = [float(v) for v in np.round(uniform.mean(axis=0), 3)]
    apt_mean = [float(v) for v in np.round(apt.mean(axis=0), 3)]
    target = uniform_mean[-1]
    apt_budget = BUDGETS[-1]
    apt_accuracy = apt_mean[-1]
    for budget, accuracy in zip(BUDGETS, apt_mean):
        if accuracy >= target:
            apt_budget = budget
            apt_accuracy = accuracy
            break
    fewer = 1.0 - (apt_budget / BUDGETS[-1])
    return {
        "label": "Simulation, synthetic units",
        "n_units": N_UNITS,
        "tau": TAU,
        "prior": [PRIOR_A, PRIOR_B],
        "epsilon": EPSILON,
        "seeds": [int(s) for s in seeds] if not isinstance(seeds, range) else [seeds.start, seeds.stop - 1],
        "n_seeds": len(list(seeds)) if not isinstance(seeds, range) else (seeds.stop - seeds.start),
        "budgets": BUDGETS,
        "uniform": uniform_mean,
        "apt": apt_mean,
        "headline": {
            "apt_budget": apt_budget,
            "apt_accuracy": apt_accuracy,
            "uniform_budget": BUDGETS[-1],
            "uniform_accuracy": target,
            "fewer_calls": round(fewer, 3),
            "text": (
                f"APT at {apt_budget:,} calls ({apt_accuracy:.1%}) beats uniform at "
                f"{BUDGETS[-1]:,} ({target:.1%}): {fewer:.0%} fewer calls."
            ),
        },
        "method": (
            "Locatelli, Gutzeit & Carpentier 2016, APT index "
            "sqrt(n)*(|posterior mean - tau| + 0.02). "
            "Posterior is Beta(2+k, 6+n-k). One warm-up call per unit. "
            "Synthetic units, not the demo district."
        ),
    }


def ensure_results() -> dict:
    if RESULTS_PATH.exists():
        return json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
    payload = summarise(range(30))
    RESULTS_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


if __name__ == "__main__":
    payload = summarise(range(30))
    RESULTS_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(payload["headline"]["text"])
    print("uniform", payload["uniform"])
    print("apt    ", payload["apt"])
