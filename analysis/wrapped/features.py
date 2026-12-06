"""Pick-level features: one row per pick with everything the insights need.

Sign convention (same as the site's schema): games.spread is the HOME team's line, negative =
home favored. A side's "line" below is from that side's perspective, so negative = favored.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from teams import CONFERENCE, DIVISION

FORM_GAMES = 3          # recent-form window, in games
SESSION_GAP = pd.Timedelta(minutes=45)
FLIP_GRACE = pd.Timedelta(seconds=5)
IMPORTED_WEEKS = {1}    # week 1 picks were bulk-imported — their timestamps aren't real


def build_picks(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    games = _game_features(frames["games"])
    df = frames["picks"].merge(games, left_on="game_id", right_on="id", suffixes=("", "_game"))
    df = df.drop(columns=["id_game", "week_game"])
    participants = frames["participants"].set_index("id")
    df["name"] = df.participant_id.map(participants.name)
    df["login"] = df.participant_id.map(participants.auth0_id)

    spread = df.pick_type == "spread"
    home = df.selection == "home"
    df["team_backed"] = np.where(spread, np.where(home, df.home_team, df.away_team), None)
    df["team_faded"] = np.where(spread, np.where(home, df.away_team, df.home_team), None)
    df["is_home"] = np.where(spread, home, np.nan)
    backed_line = np.where(home, df.spread, -df.spread)
    df["backed_line"] = np.where(spread, backed_line, np.nan)
    df["is_favorite"] = np.where(spread & (df.spread != 0), backed_line < 0, np.nan)
    df["is_over"] = np.where(~spread, df.selection == "over", np.nan)
    df["division_backed"] = df.team_backed.map(DIVISION)
    df["conference_backed"] = df.team_backed.map(CONFERENCE)

    _add_form(df, frames["games"])
    _add_consensus(df)
    _add_margin(df)
    _add_timing(df)
    return df


def _game_features(games: pd.DataFrame) -> pd.DataFrame:
    g = games.copy()
    # Where a game's line ranks within its week's slate (0 = smallest, 1 = biggest). "Big
    # spread" only means something relative to what was on the board that week.
    g["line_pct"] = g.groupby("week").spread.transform(lambda s: s.abs().rank(pct=True))
    g["total_pct"] = g.groupby("week").over_under.rank(pct=True)
    local = g.game_time
    g["slot"] = np.select(
        [local.dt.dayofweek == 3, local.dt.dayofweek == 0,
         (local.dt.dayofweek == 6) & (local.dt.hour >= 19), local.dt.dayofweek == 6],
        ["TNF", "MNF", "SNF", "Sunday"], default="Other",   # Other = Saturday / holiday games
    )
    g["is_primetime"] = g.slot.isin(["TNF", "MNF", "SNF"])
    return g


def _team_results(games: pd.DataFrame) -> pd.DataFrame:
    """One row per team per final game: covered the spread? won straight up?"""
    final = games[games.is_final & games.home_score.notna() & games.spread.notna()]
    rows = []
    for side, opp, sign in (("home", "away", 1), ("away", "home", -1)):
        margin = final[f"{side}_score"] - final[f"{opp}_score"]
        rows.append(pd.DataFrame({
            "team": final[f"{side}_team"], "week": final.week, "game_time": final.game_time,
            "covered": (margin + sign * final.spread) > 0, "won": margin > 0,
        }))
    return pd.concat(rows).sort_values("game_time")


def _add_form(df: pd.DataFrame, games: pd.DataFrame) -> None:
    """ATS covers and straight-up wins over each team's last FORM_GAMES games before the week."""
    results = _team_results(games)

    def form(team: str, week: int) -> tuple[float, float]:
        prior = results[(results.team == team) & (results.week < week)].tail(FORM_GAMES)
        if len(prior) < 2:
            return np.nan, np.nan
        return prior.covered.mean(), prior.won.mean()

    cache: dict[tuple[str, int], tuple[float, float]] = {}
    for col, team_col in (("backed", "team_backed"), ("faded", "team_faded")):
        vals = [cache.setdefault((t, w), form(t, w)) if t else (np.nan, np.nan)
                for t, w in zip(df[team_col], df.week)]
        df[f"{col}_ats_form"] = [v[0] for v in vals]
        df[f"{col}_su_form"] = [v[1] for v in vals]
    # >0: backed the team that's been covering more lately (momentum); <0: backed the slumping one.
    df["form_edge"] = df.backed_ats_form - df.faded_ats_form

    # Season-to-date straight-up record entering the week (for bandwagon detection).
    def season_pct(team: str, week: int) -> float:
        prior = results[(results.team == team) & (results.week < week)]
        return prior.won.mean() if len(prior) >= 3 else np.nan

    pct_cache: dict[tuple[str, int], float] = {}
    for col, team_col in (("backed", "team_backed"), ("faded", "team_faded")):
        df[f"{col}_win_pct"] = [pct_cache.setdefault((t, w), season_pct(t, w)) if t else np.nan
                                for t, w in zip(df[team_col], df.week)]
    better = df.backed_win_pct > df.faded_win_pct
    df["backed_better_record"] = better.astype(float).where(
        df.backed_win_pct.notna() & df.faded_win_pct.notna() & (df.backed_win_pct != df.faded_win_pct))


def _add_consensus(df: pd.DataFrame) -> None:
    """Did this pick side with the league majority on that game (excluding the picker)?"""
    counts = df.groupby(["game_id", "pick_type", "selection"]).size()
    totals = df.groupby(["game_id", "pick_type"]).size()
    same = df.set_index(["game_id", "pick_type", "selection"]).index.map(counts).to_numpy() - 1
    others = df.set_index(["game_id", "pick_type"]).index.map(totals).to_numpy() - 1
    other_side = others - same
    df["consensus_n"] = others
    df["agrees_with_majority"] = np.where((others == 0) | (same == other_side), np.nan, same > other_side)


def _add_margin(df: pd.DataFrame) -> None:
    """How far past the line the pick landed: positive = beat it by that much, negative = missed by."""
    final = df.is_final & df.home_score.notna()
    diff = df.home_score - df.away_score
    total = df.home_score + df.away_score
    margin = np.select(
        [df.selection == "home", df.selection == "away", df.selection == "over", df.selection == "under"],
        [diff + df.spread, -(diff + df.spread), total - df.over_under, df.over_under - total],
        default=np.nan,
    )
    df["cover_margin"] = np.where(final, margin, np.nan)


def _add_timing(df: pd.DataFrame) -> None:
    real = ~df.week.isin(IMPORTED_WEEKS)
    df["timed"] = real
    df["hrs_after_lock"] = np.where(real, (df.created_at - df.lines_locked_at).dt.total_seconds() / 3600, np.nan)
    df["hrs_before_kickoff"] = np.where(real, (df.game_time - df.created_at).dt.total_seconds() / 3600, np.nan)
    df["created_dow"] = df.created_at.dt.dayofweek       # 0=Mon .. 6=Sun, Central time
    df["created_hour"] = df.created_at.dt.hour
    df["flipped"] = (df.updated_at - df.created_at) > FLIP_GRACE

    # A "sitting" = picks entered with no gap longer than SESSION_GAP, per person per week.
    df.sort_values(["participant_id", "week", "created_at"], inplace=True)
    gap = df.groupby(["participant_id", "week"]).created_at.diff()
    df["session"] = (gap.isna() | (gap > SESSION_GAP)).groupby([df.participant_id, df.week]).cumsum()
    df.reset_index(drop=True, inplace=True)
