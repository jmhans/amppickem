"""When people pick. Week 1 is excluded (bulk-imported, so its timestamps aren't real).

No 50/50 baseline exists for timing, so labels come from league percentiles plus a minimum
absolute level — being the league's most extreme early bird by 3 minutes isn't a trait.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

MIN_WEEKS = 6
BLOCKS = ["Tue", "Wed", "Thu", "Fri", "Sat", "Sun AM", "Sun PM", "Mon"]
# Without a standout habit, people are named for when they usually pick.
HABIT_LABELS = {
    "Tue": "Tuesday Planner", "Wed": "Midweek Mapper", "Thu": "Thursday Regular",
    "Fri": "Friday Finalizer", "Sat": "Saturday Studier", "Sun AM": "Sunday Coffee Picker",
    "Sun PM": "Game-Day Gambler", "Mon": "Monday Holdout",
}


def _block(dow: pd.Series, hour: pd.Series) -> pd.Series:
    names = {0: "Mon", 1: "Tue", 2: "Wed", 3: "Thu", 4: "Fri", 5: "Sat"}
    return pd.Series(np.where(dow == 6, np.where(hour < 12, "Sun AM", "Sun PM"), dow.map(names)), index=dow.index)


def timing(df: pd.DataFrame) -> tuple[dict[int, dict], pd.DataFrame]:
    t = df[df.timed].copy()
    t["block"] = _block(t.created_dow, t.created_hour)
    rows = {}
    for pid, mine in t.groupby("participant_id"):
        weeks = mine.groupby("week")
        sessions = weeks.session.nunique()
        blocks = mine.block.value_counts(normalize=True).reindex(BLOCKS, fill_value=0.0)
        rows[pid] = {
            "weeks": int(sessions.size),
            "median_hrs_after_lock": float(mine.hrs_after_lock.median()),
            "median_hrs_before_kickoff": float(mine.hrs_before_kickoff.median()),
            "sessions_per_week": float(sessions.mean()),
            "one_sitting_rate": float((sessions == 1).mean()),
            "last_minute_share": float((mine.hrs_before_kickoff < 1).mean()),
            "late_night_share": float(mine.created_hour.between(0, 4).mean()),
            "sun_am_share": float(blocks["Sun AM"]),
            "flips": int(mine.flipped.sum()),
            "favorite_block": blocks.idxmax(),
            "blocks": {b: round(float(v), 3) for b, v in blocks.items()},
        }
    table = pd.DataFrame.from_dict(rows, orient="index")
    pct = table.rank(pct=True, numeric_only=True)

    rules = [  # (label, qualifies, strength 0..1)
        ("Early Bird", lambda r, q: q.median_hrs_after_lock <= 0.12 and r.median_hrs_after_lock < 24,
         lambda r, q: 1 - q.median_hrs_after_lock),
        ("Sunday Morning Scrambler", lambda r, q: r.sun_am_share >= 0.4 and q.sun_am_share >= 0.85,
         lambda r, q: q.sun_am_share),
        ("Buzzer Beater", lambda r, q: r.last_minute_share >= 0.2 and q.last_minute_share >= 0.88,
         lambda r, q: q.last_minute_share),
        ("Night Owl", lambda r, q: r.late_night_share >= 0.15 and q.late_night_share >= 0.88,
         lambda r, q: q.late_night_share),
        ("Piecemeal Picker", lambda r, q: r.sessions_per_week >= 2.5 and q.sessions_per_week >= 0.88,
         lambda r, q: q.sessions_per_week),
        ("Waffler", lambda r, q: r.flips >= 3, lambda r, q: q.flips),
        ("One-and-Done", lambda r, q: r.one_sitting_rate >= 0.85 and q.one_sitting_rate >= 0.75,
         lambda r, q: q.one_sitting_rate - 0.05),
    ]
    out = {}
    for pid, r in table.iterrows():
        q = pct.loc[pid]
        hits = [(strength(r, q), label) for label, test, strength in rules if r.weeks >= MIN_WEEKS and test(r, q)]
        hits.sort(reverse=True)
        info = rows[pid] | {"labels": [label for _, label in hits]}
        info["label"] = hits[0][1] if hits else HABIT_LABELS[r.favorite_block]
        out[pid] = info
    profile = table[["median_hrs_after_lock", "sessions_per_week", "one_sitting_rate",
                     "last_minute_share", "late_night_share", "sun_am_share"]]
    return out, profile
