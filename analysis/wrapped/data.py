"""Read-only pull of the active season's picks, games, and participants.

Connects to POSTGRES_URL from the repo's .env.local — always the DEV database; local tools never
touch prod. For current-season data, reset the dev branch from prod in Neon first, then run
build.py --refresh. The session is forced read-only, and results are cached as parquet under
out/cache so re-running the analysis doesn't touch the database.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import psycopg

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "out"
CACHE = OUT / "cache"
TZ = "America/Chicago"

QUERIES = {
    "season": """
        select id, year, name, first_week, last_week, picks_per_week
        from amppickem.seasons where is_active
    """,
    "participants": """
        select id, name, auth0_id, is_active from amppickem.participants
    """,
    "games": """
        select g.id, g.week, g.home_team, g.away_team, g.spread, g.over_under,
               g.home_score, g.away_score, g.is_final, g.game_time, g.lines_locked_at
        from amppickem.games g join amppickem.seasons s on s.id = g.season_id and s.is_active
    """,
    "picks": """
        select p.id, p.participant_id, p.game_id, p.week, p.pick_type, p.selection,
               p.line_at_pick, p.result, p.created_at, p.updated_at
        from amppickem.picks p join amppickem.seasons s on s.id = p.season_id and s.is_active
    """,
}
# Stored as `timestamp without time zone`, written in UTC (Neon's now() and drizzle's Date
# serialization) — localize as UTC, then convert for anything day/hour based.
TIMESTAMPS = {"games": ["game_time", "lines_locked_at"], "picks": ["created_at", "updated_at"]}


def load_env(path: Path = ROOT / ".env.local") -> dict[str, str]:
    env = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            env[key.strip()] = value.strip().strip("'\"")
    return env


def load(refresh: bool = False) -> dict[str, pd.DataFrame]:
    """{'season', 'participants', 'games', 'picks'} as DataFrames, from cache unless refresh."""
    CACHE.mkdir(parents=True, exist_ok=True)
    paths = {name: CACHE / f"{name}.parquet" for name in QUERIES}
    if refresh or not all(p.exists() for p in paths.values()):
        _pull(paths)
    frames = {name: pd.read_parquet(path) for name, path in paths.items()}
    for name, cols in TIMESTAMPS.items():
        for col in cols:
            frames[name][col] = pd.to_datetime(frames[name][col]).dt.tz_localize("UTC").dt.tz_convert(TZ)
    return frames


def _pull(paths: dict[str, Path]) -> None:
    url = load_env()["POSTGRES_URL"]
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute("SET default_transaction_read_only = on")
        for name, query in QUERIES.items():
            cur = conn.execute(query)
            df = pd.DataFrame(cur.fetchall(), columns=[d.name for d in cur.description])
            df.to_parquet(paths[name], index=False)
