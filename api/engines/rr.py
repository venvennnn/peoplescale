"""E4. Forced-response randomised response.

Warner, S. L. (1965). Randomized response: a survey technique for
eliminating evasive answer bias. JASA, 60(309), 63–69.

The script is a forced-response design in that family. With probability
p_f = 0.25 the respondent is instructed to say "haan" because their
birthday falls in January–March, regardless of the sensitive question.
Otherwise they answer the sensitive question truthfully.

Only the yes/no is stored, and it is never returned joined to a
household. For a unit or a block:

    λ̂ = (number of "haan") / n
    π̂ = (λ̂ − p_f) / (1 − p_f)
    SE(π̂) = sqrt(λ̂ (1 − λ̂) / n) / (1 − p_f)
    90% CI = π̂ ± 1.645 · SE, clipped to [0, 1]
"""

from __future__ import annotations

import math
from dataclasses import dataclass

P_FORCED = 0.25
Z_90 = 1.645


@dataclass(frozen=True)
class RREstimate:
    n: int
    yes: int
    lam: float
    pi: float
    se: float
    ci_low: float
    ci_high: float
    p_forced: float = P_FORCED

    def as_dict(self) -> dict:
        return {
            "n": self.n,
            "yes": self.yes,
            "lambda": self.lam,
            "pi": self.pi,
            "se": self.se,
            "ci_low": self.ci_low,
            "ci_high": self.ci_high,
            "p_forced": self.p_forced,
        }


def estimate(yes: int, n: int, p_forced: float = P_FORCED) -> RREstimate | None:
    """Unbiased estimate of the sensitive-question prevalence.

    Returns None when there are no answers. A negative estimate, which
    happens when "haan" comes in below the forced-yes rate, is clipped
    into [0, 1] together with the interval.
    """
    if n < 0 or yes < 0 or yes > n:
        raise ValueError(f"invalid randomised-response counts yes={yes} n={n}")
    if n == 0:
        return None
    if not 0 < p_forced < 1:
        raise ValueError("forced-yes probability must be in (0, 1)")
    lam = yes / n
    pi = (lam - p_forced) / (1.0 - p_forced)
    se_lam = math.sqrt(lam * (1.0 - lam) / n)
    se = se_lam / (1.0 - p_forced)
    lo = pi - Z_90 * se
    hi = pi + Z_90 * se
    return RREstimate(
        n=n,
        yes=yes,
        lam=float(lam),
        pi=float(min(1.0, max(0.0, pi))),
        se=float(se),
        ci_low=float(min(1.0, max(0.0, lo))),
        ci_high=float(min(1.0, max(0.0, hi))),
        p_forced=float(p_forced),
    )


def parse_yes_no(transcript: str) -> str | None:
    """Map a short reply to ``haan`` or ``nahi``. Returns None if it is neither.

    The stored value is the canonical word, not the raw transcript, so
    a later aggregate cannot be traced back through phrasing.
    """
    text = (transcript or "").strip().lower()
    if not text:
        return None
    # Take the first token so "haan ji" and "nahi ji" still count.
    token = text.replace("।", " ").replace(".", " ").split()[0]
    token = token.strip("\"'`.,!?")
    yes = {"haan", "ha", "han", "yes", "y", "हां", "हाँ", "हा", "ஆம்", "ಹೌದು"}
    no = {"nahi", "nahin", "nai", "no", "n", "नहीं", "नही", "ना", "இல்லை", "ಇಲ್ಲ"}
    if token in yes:
        return "haan"
    if token in no:
        return "nahi"
    if "हाँ" in text or "हां" in text:
        return "haan"
    if "नहीं" in text or "नही" in text:
        return "nahi"
    return None
