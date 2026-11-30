"""E2. Beta-binomial model of a delivery unit, with depot-level partial pooling.

Each unit u has θ_u, the share of its households that were short-changed.
After n_u calls and k_u short-changed calls the likelihood is binomial.
Units supplied by the same depot share a Beta prior fit by the method
of moments, so a shop with two calls borrows strength from its depot
without being overwritten by it.

References
----------
Kleinman, J. C. (1973). Proportions with extraneous variance:
    single and independent samples. JASA, 68(341), 46–54.
    Method of moments for the beta-binomial.
Gelman, A. et al. Bayesian Data Analysis (3rd ed.), chapter 5.
    Beta posterior and central credible intervals.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.stats import beta as beta_dist


@dataclass(frozen=True)
class BetaSummary:
    """A Beta(alpha, beta) distribution and the quantities the UI shows."""

    alpha: float
    beta: float

    @property
    def mean(self) -> float:
        return float(self.alpha / (self.alpha + self.beta))

    def credible_interval(self, mass: float = 0.90) -> tuple[float, float]:
        """Central credible interval. Default is 90%, so the tails are 5% each.

        Uses ``scipy.stats.beta.ppf``. The interval is monotone in the
        requested mass: a 95% interval contains the 90% interval.
        """
        tail = (1.0 - mass) / 2.0
        lo = float(beta_dist.ppf(tail, self.alpha, self.beta))
        hi = float(beta_dist.ppf(1.0 - tail, self.alpha, self.beta))
        return lo, hi

    def p_above(self, tau: float) -> float:
        """P(θ > τ) = 1 − F(τ). ``beta.sf`` is the survival function."""
        return float(beta_dist.sf(tau, self.alpha, self.beta))

    def verdict(self, tau: float) -> str:
        """Flag if P(θ > τ) > 0.90, Clear if P(θ > τ) < 0.10, else Uncertain."""
        p = self.p_above(tau)
        if p > 0.90:
            return "Flag"
        if p < 0.10:
            return "Clear"
        return "Uncertain"

    def density(self, points: int = 200) -> list[dict[str, float]]:
        """PDF on (0, 1), ``points`` samples, for the charts."""
        xs = np.linspace(0.001, 0.999, points)
        ys = beta_dist.pdf(xs, self.alpha, self.beta)
        return [{"x": float(x), "y": float(y)} for x, y in zip(xs, ys)]


def posterior(prior_alpha: float, prior_beta: float, k: int, n: int) -> BetaSummary:
    """Beta(α + k, β + n − k). Conjugate update for a binomial likelihood."""
    if n < 0 or k < 0 or k > n:
        raise ValueError(f"invalid counts k={k} n={n}")
    if prior_alpha <= 0 or prior_beta <= 0:
        raise ValueError("prior parameters must be positive")
    return BetaSummary(alpha=float(prior_alpha) + k, beta=float(prior_beta) + (n - k))


def fit_depot_prior(
    proportions: list[float],
    counts: list[int],
    hyper_alpha: float = 1.0,
    hyper_beta: float = 1.0,
    hyper_weight: float = 2.0,
) -> tuple[float, float]:
    """Empirical-Bayes Beta prior for one depot, by the method of moments.

    ``proportions`` are the unit-level k/n values and ``counts`` are the
    n's. The between-unit variance is reduced by the average binomial
    sampling variance (Kleinman 1973). The resulting concentration is
    shrunk toward a weak Beta(1, 1) hyperprior so a depot with two shops
    cannot produce a prior that swamps the data. Alpha and beta are then
    floored at 1.

    With fewer than two units there is no between-unit variance to
    estimate, and the weak hyperprior is returned as-is (already ≥ 1).
    """
    if len(proportions) != len(counts):
        raise ValueError("proportions and counts must be the same length")
    usable = [(p, n) for p, n in zip(proportions, counts) if n > 0 and 0.0 <= p <= 1.0]
    if len(usable) < 2:
        return float(hyper_alpha), float(hyper_beta)

    ps = np.array([p for p, _ in usable], dtype=float)
    ns = np.array([n for _, n in usable], dtype=float)
    weights = ns / ns.sum()
    mean = float(np.sum(weights * ps))
    # Weighted variance of the observed proportions.
    var = float(np.sum(weights * (ps - mean) ** 2))
    # Variance we would expect from binomial sampling alone.
    sampling = float(np.sum(weights * (ps * (1.0 - ps) / ns)))
    excess = var - sampling

    if mean <= 0.0 or mean >= 1.0 or excess <= 1e-8:
        concentration = hyper_alpha + hyper_beta
    else:
        # Method of moments: prior variance = μ(1-μ)/(α+β+1) = excess.
        concentration = mean * (1.0 - mean) / excess - 1.0
        if concentration < 2.0:
            concentration = 2.0
        if concentration > 80.0:
            concentration = 80.0

    n_units = float(len(usable))
    shrunk = (hyper_weight * (hyper_alpha + hyper_beta) + n_units * concentration) / (
        hyper_weight + n_units
    )
    alpha = max(1.0, mean * shrunk)
    beta = max(1.0, (1.0 - mean) * shrunk)
    # Keep the weak hyperprior from being washed out of a tiny depot:
    # mix a fixed pseudo-count of Beta(hyper) back in.
    alpha = (hyper_weight * hyper_alpha + n_units * alpha) / (hyper_weight + n_units)
    beta = (hyper_weight * hyper_beta + n_units * beta) / (hyper_weight + n_units)
    return max(1.0, float(alpha)), max(1.0, float(beta))


def variance_share(groups: dict[str, list[float]]) -> float:
    """Share of variance of posterior means that sits between depots.

    ANOVA decomposition on the unit-level posterior means. Returns
    SS_between / (SS_between + SS_within). A value near 1 means depots
    differ from each other more than shops differ inside a depot, which
    is the numerical companion of an "upstream" tag.
    """
    labels = [label for label, values in groups.items() if values]
    if len(labels) < 2:
        return 0.0
    all_values = [v for label in labels for v in groups[label]]
    if len(all_values) < 2:
        return 0.0
    grand = float(np.mean(all_values))
    ss_between = 0.0
    ss_within = 0.0
    for label in labels:
        values = groups[label]
        depot_mean = float(np.mean(values))
        ss_between += len(values) * (depot_mean - grand) ** 2
        ss_within += float(np.sum((np.array(values) - depot_mean) ** 2))
    total = ss_between + ss_within
    if total <= 0:
        return 0.0
    return float(ss_between / total)


def binarise_shortfall(shortfall_lo: float, threshold: float) -> bool:
    """Turn an interval-censored answer into the bit the beta-binomial uses.

    Today a call is short-changed when the lower bound of the shortfall
    exceeds the scheme threshold (10% of entitlement for NFSA). That is
    a hard cut of a censored observation.

    TODO(interval-censored likelihood): the household reported a range,
    so the shortfall itself is an interval [short_lo, short_hi]. The
    observation is censored, not binary. The full likelihood for one
    call is the probability, under θ, that a latent shortfall falls
    above the threshold, which needs a measurement model linking the
    spoken interval to that latent value. The next version should
    integrate that window instead of collapsing it to a bit, and feed
    the resulting likelihood into the same Beta prior. Until that
    exists, ``binarise_shortfall`` is the documented approximation and
    the only path the posterior uses.
    """
    return float(shortfall_lo) > float(threshold)
