"""Pick-style dimensions. Each is a yes/no question asked of every relevant pick, compared
with the rest of the league's rate (not 50/50: this league takes favorites 2 to 1, so a
50/50 baseline would call nearly everyone a chalk eater)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import pandas as pd

from .common import Finding, binom_p


@dataclass(frozen=True)
class Dimension:
    key: str
    yes_label: str
    no_label: str
    yes_text: str       # "{share} of your spread picks were favorites"
    no_text: str
    question: Callable[[pd.DataFrame], pd.Series]   # True/False per pick, NaN = not applicable
    weight: float = 1.0


def _flag(col: str, where: Callable[[pd.DataFrame], pd.Series] | None = None):
    def q(df: pd.DataFrame) -> pd.Series:
        s = df[col].astype(float)
        return s if where is None else s.where(where(df))
    return q


DIMENSIONS = [
    Dimension("favorite", "Chalk Eater", "Underdog Whisperer",
              "{share} of your spread picks were favorites", "{share} of your spread picks were underdogs",
              _flag("is_favorite")),
    Dimension("home", "Homebody", "Road Warrior",
              "{share} of your spread picks were home teams", "{share} of your spread picks were road teams",
              _flag("is_home")),
    Dimension("over", "Over Achiever", "Under Lord",
              "{share} of your totals picks were overs", "{share} of your totals picks were unders",
              _flag("is_over")),
    Dimension("spread_mix", "Spread Purist", "Totals Tourist",
              "{share} of your picks were spreads", "{share} of your picks were over/unders",
              lambda df: (df.pick_type == "spread").astype(float),
              # Tested on every pick, so it's always the most "significant" — and the dullest
              # persona. Keep it as a runner-up trait rather than letting it win.
              weight=0.35),
    Dimension("big_lines", "Big Spread Hunter", "Coin-Flip Connoisseur",
              "{share} of your spread picks came from the week's biggest lines",
              "{share} of your spread picks came from the week's closest lines",
              lambda df: (df.line_pct > 0.5).astype(float).where((df.pick_type == "spread") & (df.line_pct != 0.5))),
    Dimension("high_totals", "Shootout Seeker", "Slugfest Specialist",
              "{share} of your totals picks were the week's highest-scoring projections",
              "{share} of your totals picks were the week's lowest-scoring projections",
              lambda df: (df.total_pct > 0.5).astype(float).where((df.pick_type == "over_under") & (df.total_pct != 0.5))),
    Dimension("momentum", "Momentum Rider", "Bounce-Back Believer",
              "{share} of the time you backed the team covering more lately",
              "{share} of the time you backed the team that's been failing to cover",
              lambda df: (df.form_edge > 0).astype(float).where(df.form_edge.notna() & (df.form_edge != 0))),
    Dimension("herd", "Herd Animal", "Lone Wolf",
              "{share} of your picks sided with the league majority",
              "{share} of your picks went against the league majority",
              lambda df: df.agrees_with_majority.astype(float)),
    Dimension("primetime", "Prime Time Player", "Sunday Afternoon Purist",
              "{share} of your picks were prime-time games", "{share} of your picks were Sunday-afternoon games",
              lambda df: df.is_primetime.astype(float)),
]


def style_findings(df: pd.DataFrame) -> tuple[dict[int, list[Finding]], pd.DataFrame]:
    """Per participant: one Finding per dimension (whichever direction they lean), plus a
    participant x dimension table of yes-shares (used for style twins and the league summary)."""
    answers = {d.key: d.question(df) for d in DIMENSIONS}
    findings: dict[int, list[Finding]] = {}
    shares = {}
    for pid, idx in df.groupby("participant_id").groups.items():
        mine = df.index.isin(idx)
        out, row = [], {}
        for d in DIMENSIONS:
            a = answers[d.key]
            own, rest = a[mine].dropna(), a[~mine].dropna()
            n, k = len(own), int(own.sum())
            if n == 0:
                continue
            share, base = k / n, rest.mean()
            row[d.key] = share
            yes = share >= base
            out.append(Finding(
                dimension=d.key,
                label=d.yes_label if yes else d.no_label,
                headline=(d.yes_text if yes else d.no_text).format(share=f"{(share if yes else 1 - share):.0%}"),
                p=binom_p(k, n, base), n=n, weight=d.weight,
                facts={"share": round(share if yes else 1 - share, 3),
                       "league_share": round(base if yes else 1 - base, 3), "picks": n},
            ))
        findings[pid] = out
        shares[pid] = row
    return findings, pd.DataFrame.from_dict(shares, orient="index")
