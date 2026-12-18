"""Small, dependency-free statistics helpers used by the analytics service."""

import math
from typing import Dict, Optional, Tuple

Z95 = 1.959963984540054


def wilson_ci(successes: int, n: int, z: float = Z95) -> Tuple[float, float]:
    """Wilson score interval for a proportion, returned in percent."""
    if n <= 0:
        return (0.0, 0.0)
    p = successes / n
    denom = 1.0 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = (z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / denom
    return (round(max(0.0, centre - half) * 100, 1), round(min(1.0, centre + half) * 100, 1))


def rate(successes: int, n: int) -> float:
    return round(successes / n * 100.0, 1) if n else 0.0


def two_by_two(
    pwd_yes: int, pwd_n: int, non_yes: int, non_n: int, z: float = Z95
) -> Dict[str, Optional[float]]:
    """Gap, odds ratio and chi-square test for PWD vs non-PWD access counts.

    Returns the percentage-point difference with a Wald 95% CI, the odds ratio
    with a Woolf (log) 95% CI (Haldane 0.5 correction when a cell is empty),
    and the Pearson chi-square p-value (1 df).
    """
    out: Dict[str, Optional[float]] = {
        "gap_pp": None,
        "gap_ci_low": None,
        "gap_ci_high": None,
        "odds_ratio": None,
        "or_ci_low": None,
        "or_ci_high": None,
        "chi_square": None,
        "p_value": None,
    }
    if pwd_n <= 0 or non_n <= 0:
        return out

    p1, p0 = pwd_yes / pwd_n, non_yes / non_n
    diff = p1 - p0
    se = math.sqrt(p1 * (1 - p1) / pwd_n + p0 * (1 - p0) / non_n)
    out["gap_pp"] = round(diff * 100, 2)
    out["gap_ci_low"] = round((diff - z * se) * 100, 2)
    out["gap_ci_high"] = round((diff + z * se) * 100, 2)

    a, b = pwd_yes, pwd_n - pwd_yes
    c, d = non_yes, non_n - non_yes
    if 0 in (a, b, c, d):
        a, b, c, d = a + 0.5, b + 0.5, c + 0.5, d + 0.5
    odds = (a * d) / (b * c)
    se_log = math.sqrt(1 / a + 1 / b + 1 / c + 1 / d)
    out["odds_ratio"] = round(odds, 3)
    out["or_ci_low"] = round(math.exp(math.log(odds) - z * se_log), 3)
    out["or_ci_high"] = round(math.exp(math.log(odds) + z * se_log), 3)

    total = pwd_n + non_n
    yes_total = pwd_yes + non_yes
    no_total = total - yes_total
    if yes_total and no_total:
        chi2 = 0.0
        for observed, row_n, col_n in (
            (pwd_yes, pwd_n, yes_total),
            (pwd_n - pwd_yes, pwd_n, no_total),
            (non_yes, non_n, yes_total),
            (non_n - non_yes, non_n, no_total),
        ):
            expected = row_n * col_n / total
            chi2 += (observed - expected) ** 2 / expected
        out["chi_square"] = round(chi2, 3)
        # Survival function of chi-square with 1 df.
        out["p_value"] = round(math.erfc(math.sqrt(chi2 / 2.0)), 5)
    return out
