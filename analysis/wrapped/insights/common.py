"""Shared scoring: a finding only counts when it's both unusual for this league and unlikely
to be luck, so nobody gets forced into a label."""
from __future__ import annotations

from dataclasses import dataclass, field
from math import comb, log10

P_MAX = 0.05     # a trait must be this unlikely under the league-baseline null to count
MIN_PICKS = 15   # ...and rest on at least this many relevant picks


@dataclass
class Finding:
    dimension: str
    label: str          # persona-style name, e.g. "Underdog Whisperer"
    headline: str       # one-line plain statement of the evidence
    p: float
    n: int
    facts: dict = field(default_factory=dict)   # numbers for the card + commentary drafting
    weight: float = 1.0  # <1 for dimensions that are significant easily but make dull headlines

    @property
    def qualifies(self) -> bool:
        return self.p < P_MAX and self.n >= MIN_PICKS

    @property
    def strength(self) -> float:
        return self.weight * -log10(max(self.p, 1e-12))


def binom_p(k: int, n: int, p0: float) -> float:
    """Exact two-sided binomial test: P(an outcome at least as unlikely as k of n | rate p0)."""
    if n == 0:
        return 1.0
    p0 = min(max(p0, 1e-9), 1 - 1e-9)
    probs = [comb(n, i) * p0 ** i * (1 - p0) ** (n - i) for i in range(n + 1)]
    observed = probs[k] * (1 + 1e-9)
    return min(1.0, sum(p for p in probs if p <= observed))


def strongest(findings: list[Finding], limit: int = 3) -> list[Finding]:
    return sorted((f for f in findings if f.qualifies), key=lambda f: f.strength, reverse=True)[:limit]
