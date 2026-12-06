"""Pick twins: who made the most similar picks, who took the opposite side most, and who
picks in the most similar *style*. Entries owned by the same login never pair with each other."""
from __future__ import annotations

import numpy as np
import pandas as pd


def twins(df: pd.DataFrame, style_shares: pd.DataFrame, timing: pd.DataFrame) -> dict[int, dict]:
    people = sorted(df.participant_id.unique())
    names = df.groupby("participant_id").name.first()
    login = df.groupby("participant_id").login.first()

    # Exact picks as a person x (game, type, side) 0/1 matrix; cosine = shared / sqrt(n_a * n_b).
    key = df.game_id.astype(str) + ":" + df.pick_type + ":" + df.selection
    exact = pd.crosstab(df.participant_id, key).reindex(people).clip(upper=1).to_numpy(float)
    same = exact @ exact.T
    sizes = np.sqrt(np.diag(same))
    cosine = same / np.outer(sizes, sizes)

    # Same game & type, opposite side.
    slot = df.game_id.astype(str) + ":" + df.pick_type
    shared_slot = pd.crosstab(df.participant_id, slot).reindex(people).clip(upper=1).to_numpy(float)
    shared = shared_slot @ shared_slot.T          # games both picked (same type)
    opposite = shared - same

    style = _style_similarity(style_shares.join(timing, how="left").reindex(people))

    blocked = np.equal.outer(login.reindex(people).to_numpy(), login.reindex(people).to_numpy())
    out = {}
    for i, pid in enumerate(people):
        mask = blocked[i]
        twin = _best(cosine[i], mask)
        # Nemesis: most opposite-side picks, by rate with a little shrinkage so 2-for-2 can't win.
        nemesis = _best((opposite[i] + 0.5) / (shared[i] + 3), mask)
        style_twin = _best(style[i], mask)
        out[pid] = {
            "twin_id": int(people[twin]), "twin_name": names[people[twin]],
            "twin_identical_picks": int(same[i, twin]), "twin_similarity": round(float(cosine[i, twin]), 3),
            "twin_shared_games": int(shared[i, twin]), "twin_opposite_picks": int(opposite[i, twin]),
            "your_picks": int(same[i, i]),
            "league_avg_identical": round(float(np.mean([same[i, j] for j in range(len(people)) if not mask[j]])), 1),
            "nemesis_id": int(people[nemesis]), "nemesis_name": names[people[nemesis]],
            "nemesis_opposite_picks": int(opposite[i, nemesis]), "nemesis_shared_games": int(shared[i, nemesis]),
            "style_twin_id": int(people[style_twin]), "style_twin_name": names[people[style_twin]],
        }
    return out


def _style_similarity(profile: pd.DataFrame) -> np.ndarray:
    z = (profile - profile.mean()) / profile.std(ddof=0).replace(0, 1)
    z = z.fillna(0).to_numpy(float)
    norms = np.linalg.norm(z, axis=1)
    norms[norms == 0] = 1
    return (z @ z.T) / np.outer(norms, norms)


def _best(scores: np.ndarray, blocked: np.ndarray) -> int:
    return int(np.argmax(np.where(blocked, -np.inf, scores)))
