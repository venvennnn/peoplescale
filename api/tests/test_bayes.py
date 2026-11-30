import pytest

from engines.bayes import BetaSummary, binarise_shortfall, fit_depot_prior, posterior, variance_share


def test_posterior_parameters():
    post = posterior(2, 6, k=3, n=5)
    assert post.alpha == 5
    assert post.beta == 8
    assert post.mean == pytest.approx(5 / 13)


def test_credible_interval_contains_the_mean_and_narrows():
    wide = BetaSummary(2, 6)
    narrow = BetaSummary(20, 60)
    wlo, whi = wide.credible_interval()
    nlo, nhi = narrow.credible_interval()
    assert wlo < wide.mean < whi
    assert nlo < narrow.mean < nhi
    assert (nhi - nlo) < (whi - wlo)
    # A higher central mass is a wider interval: ppf is monotone.
    a, b = wide.credible_interval(0.90)
    c, d = wide.credible_interval(0.95)
    assert c < a < b < d


def test_verdicts_use_the_stated_cutoffs():
    # Beta(30, 5) sits well above 0.3. Beta(2, 40) sits well below.
    assert BetaSummary(30, 5).verdict(0.3) == "Flag"
    assert BetaSummary(2, 40).verdict(0.3) == "Clear"
    assert BetaSummary(4, 4).verdict(0.3) == "Uncertain"


def test_depot_prior_floors_at_one_and_handles_a_single_shop():
    # One shop has no between-unit variance, so the weak hyperprior is returned.
    alpha, beta = fit_depot_prior([0.8], [10])
    assert (alpha, beta) == (1.0, 1.0)
    # Shops that agree more tightly than binomial noise stay on a weak prior.
    # The floor is what stops a small depot from exploding.
    alpha, beta = fit_depot_prior([0.8, 0.7, 0.9], [8, 8, 8])
    assert alpha >= 1 and beta >= 1
    # Real spread: the prior mean stays between the low shops and the high ones.
    alpha, beta = fit_depot_prior([0.9, 0.1, 0.85, 0.15], [10, 10, 10, 10])
    assert alpha >= 1 and beta >= 1
    assert 0.3 < alpha / (alpha + beta) < 0.7


def test_variance_share_is_between_zero_and_one():
    share = variance_share({"gd-2": [0.8, 0.82, 0.79], "gd-5": [0.1, 0.12, 0.08]})
    assert 0.5 < share <= 1
    assert variance_share({"only": [0.2, 0.4]}) == 0


def test_binarise_uses_the_lower_bound():
    assert binarise_shortfall(0.11, 0.10)
    assert not binarise_shortfall(0.10, 0.10)
