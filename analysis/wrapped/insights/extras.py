"""Results highlights: record, rank, best/worst weeks, streaks, MVP/kryptonite teams, the
season's worst beat and luckiest cover, and what fading yourself would have done."""
from __future__ import annotations

import pandas as pd

from teams import NAMES

MIN_TEAM_PICKS = 3


def extras(df: pd.DataFrame) -> dict[int, dict]:
    graded = df[df.result.isin(["win", "loss", "push"])].sort_values(["game_time", "created_at"])
    wins = graded[graded.result == "win"].groupby("participant_id").size()
    rank = wins.rank(ascending=False, method="min").astype(int)

    out = {}
    for pid, mine in graded.groupby("participant_id"):
        w, l, p = (int((mine.result == r).sum()) for r in ("win", "loss", "push"))
        by_week = mine.groupby("week").result.apply(lambda r: int((r == "win").sum()))
        teams = mine[mine.pick_type == "spread"].groupby("team_backed").result.agg(
            wins=lambda r: int((r == "win").sum()), losses=lambda r: int((r == "loss").sum()))
        teams = teams[teams.wins + teams.losses >= MIN_TEAM_PICKS]
        teams["pct"] = teams.wins / (teams.wins + teams.losses)
        out[pid] = {
            "record": f"{w}-{l}" + (f"-{p}" if p else ""), "wins": w, "losses": l, "pushes": p,
            "win_pct": round(w / max(w + l, 1), 3),
            "rank": int(rank.get(pid, len(rank))), "of": int(len(rank)),
            "best_week": {"week": int(by_week.idxmax()), "wins": int(by_week.max())},
            "worst_week": {"week": int(by_week.idxmin()), "wins": int(by_week.min())},
            "longest_win_streak": _streak(mine.result, "win"),
            "longest_losing_streak": _streak(mine.result, "loss"),
            "fade_yourself_record": f"{l}-{w}" + (f"-{p}" if p else ""),
            # A team only earns MVP with a winning record, and kryptonite with a losing one.
            "mvp_team": _team(teams[teams.pct > 0.5].sort_values(["pct", "wins"], ascending=False)),
            "kryptonite_team": _team(teams[teams.pct < 0.5].sort_values(["pct", "losses"], ascending=[True, False])),
            "bad_beat": _pick(mine[mine.result == "loss"].nlargest(1, "cover_margin")),
            "lucky_cover": _pick(mine[mine.result == "win"].nsmallest(1, "cover_margin")),
        }
    return out


def _streak(results: pd.Series, kind: str) -> int:
    best = run = 0
    for r in results:
        if r == "push":
            continue
        run = run + 1 if r == kind else 0
        best = max(best, run)
    return best


def _team(teams: pd.DataFrame) -> dict | None:
    if teams.empty:
        return None
    t = teams.iloc[0]
    return {"team": t.name, "team_name": NAMES[t.name], "record": f"{int(t.wins)}-{int(t.losses)}"}


def _pick(rows: pd.DataFrame) -> dict | None:
    if rows.empty:
        return None
    r = rows.iloc[0]
    if r.pick_type == "spread":
        line = r.backed_line
        desc = f"{NAMES[r.team_backed]} {'+' if line > 0 else ''}{line:g}"
    else:
        desc = f"{'Over' if r.selection == 'over' else 'Under'} {r.over_under:g}"
    return {
        "week": int(r.week), "pick": desc, "matchup": f"{r.away_team} @ {r.home_team}",
        "score": f"{r.away_team} {int(r.away_score)}, {r.home_team} {int(r.home_score)}",
        "margin": float(abs(r.cover_margin)),
    }
