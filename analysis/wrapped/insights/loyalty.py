"""Loyalty: who someone kept backing (or fading), and how.

Team/division/conference tests use a null that keeps each person's actual games and flips a
coin for the side, so a team only counts as a favorite if they backed it more than picking
those same games at random would. The middle tiers catch softer patterns: grudges, runs of
backing one team, and riding (or avoiding) teams with good records.
"""
from __future__ import annotations

from collections import Counter

import numpy as np
import pandas as pd

from teams import CONFERENCE, DIVISION, NAMES
from .common import binom_p

SIMS = 2000
STREAK_MIN = 4          # consecutive games of a team backed, to be a Serial Monogamist
GRUDGE_MIN = 5          # times faded, for a Grudge Holder


def loyalty(df: pd.DataFrame, games: pd.DataFrame, seed: int = 7) -> dict[int, dict]:
    rng = np.random.default_rng(seed)
    spreads = df[df.pick_type == "spread"]
    league_bandwagon = spreads.backed_better_record.mean()
    team_weeks = _team_weeks(games)
    out = {}
    for pid, mine in spreads.groupby("participant_id"):
        backed = mine.team_backed.tolist()
        faded = mine.team_faded.tolist()
        team_n, fade_n = Counter(backed), Counter(faded)
        top_team, top_count = team_n.most_common(1)[0]
        nemesis, nemesis_count = fade_n.most_common(1)[0]
        div_n = Counter(DIVISION[t] for t in backed)
        top_div, div_count = div_n.most_common(1)[0]
        conf_n = Counter(CONFERENCE[t] for t in backed)
        top_conf, conf_count = conf_n.most_common(1)[0]

        # Null: same games, random side. The faded team is simply the other side of each coin.
        coin = rng.random((SIMS, len(backed))) < 0.5
        b, f = np.array(backed)[None, :], np.array(faded)[None, :]
        sim_backed, sim_faded = np.where(coin, b, f), np.where(coin, f, b)
        pvals = {
            "team": _p_max(sim_backed, top_count),
            "division": _p_max(sim_backed, div_count, DIVISION),
            "conference": _p_max(sim_backed, conf_count, CONFERENCE),
            "grudge": _p_max(sim_faded, nemesis_count),
        }
        band = mine.backed_better_record.dropna()
        band_share = float(band.mean()) if len(band) else np.nan
        pvals["bandwagon"] = binom_p(int(band.sum()), len(band), league_bandwagon)
        streak_team, streak = _longest_streak(mine, team_weeks)

        facts = {
            "spread_picks": len(backed), "distinct_teams": len(team_n),
            "top_team": top_team, "top_team_name": NAMES[top_team], "top_team_count": top_count,
            "top_team_record": _record(mine[mine.team_backed == top_team].result),
            "top_division": top_div, "top_division_count": div_count,
            "top_conference": top_conf, "top_conference_share": round(conf_count / len(backed), 3),
            "nemesis_team": nemesis, "nemesis_team_name": NAMES[nemesis], "nemesis_count": nemesis_count,
            "streak_team": streak_team, "streak_team_name": NAMES[streak_team], "streak_games": streak,
            "bandwagon_share": round(band_share, 3), "league_bandwagon_share": round(league_bandwagon, 3),
            "p": {k: round(float(v), 4) for k, v in pvals.items()},
            "top_teams": [{"team": t, "count": c} for t, c in team_n.most_common(5)],
        }
        facts["tier"], facts["tier_stat"] = _tier(facts, pvals, band_share, league_bandwagon)
        out[pid] = facts
    return out


def _tier(f: dict, p: dict, band: float, league_band: float) -> tuple[str, dict]:
    """First matching tier, strongest loyalty first, plus the stat that earned it."""
    team_stat = {"value": f"{f['top_team_name']} ×{f['top_team_count']}", "caption": "the team you backed most"}
    if p["team"] < 0.02:
        return "Die-Hard", team_stat
    if p["division"] < 0.02:
        return "Division Devotee", {"value": f"{f['top_division_count']} picks",
                                    "caption": f"backing {f['top_division']} teams"}
    if p["conference"] < 0.05:
        return "Conference Loyalist", {"value": f"{f['top_conference_share']:.0%}",
                                       "caption": f"of your spread picks backed {f['top_conference']} teams"}
    if p["grudge"] < 0.10 and f["nemesis_count"] >= GRUDGE_MIN:
        return "Grudge Holder", {"value": f"{f['nemesis_team_name']} ×{f['nemesis_count']}",
                                 "caption": "the team you picked against most"}
    if f["streak_games"] >= STREAK_MIN:
        return "Serial Monogamist", {"value": f"{f['streak_games']} straight",
                                     "caption": f"{f['streak_team_name']} games you backed them in a row"}
    if p["bandwagon"] < 0.10:
        stat = {"value": f"{band:.0%}", "caption": f"of the time you backed the team with the better record "
                                                   f"(league: {league_band:.0%})"}
        return ("Bandwagoner" if band > league_band else "Rescue Shelter"), stat
    if min(p["team"], p["division"], p["conference"]) < 0.20:
        return "Casual Fan", team_stat
    return "Playing the Field", {"value": str(f["distinct_teams"]), "caption": "different teams backed"}


def _p_max(sims: np.ndarray, observed: int, group: dict | None = None) -> float:
    """Share of simulated seasons whose most-picked team (or group) reached `observed`."""
    key = group.get if group else (lambda t: t)
    return float(np.mean([Counter(map(key, row)).most_common(1)[0][1] >= observed for row in sims]))


def _team_weeks(games: pd.DataFrame) -> dict[str, list[int]]:
    weeks: dict[str, list[int]] = {}
    for g in games.itertuples():
        for team in (g.home_team, g.away_team):
            weeks.setdefault(team, []).append(g.week)
    return {t: sorted(set(w)) for t, w in weeks.items()}


def _longest_streak(mine: pd.DataFrame, team_weeks: dict[str, list[int]]) -> tuple[str, int]:
    """Longest run of a team's consecutive games (byes don't break it) that this person backed."""
    backed_weeks = mine.groupby("team_backed").week.apply(set)
    best_team, best = None, 0
    for team, weeks in backed_weeks.items():
        run = 0
        for w in team_weeks[team]:
            run = run + 1 if w in weeks else 0
            if run > best:
                best_team, best = team, run
    return best_team, best


def _record(results: pd.Series) -> str:
    w, l, p = (int((results == r).sum()) for r in ("win", "loss", "push"))
    return f"{w}-{l}" + (f"-{p}" if p else "")
