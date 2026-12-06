"""Build every participant's Wrapped content.

    python build.py            # from cached data (out/cache)
    python build.py --refresh  # re-pull from the database first (read-only)

Writes out/wrapped-<year>.json (what scripts/upload-wrapped.ts uploads; draft.py fills in the
commentary) and out/summary-<year>.csv (one row per person, for eyeballing). Commentary
already in an existing wrapped JSON is carried over, so rebuilding never loses edits.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone

import pandas as pd

import data
import features
from insights.common import strongest
from insights.extras import extras
from insights.loyalty import loyalty
from insights.style import style_findings
from insights.timing import timing
from insights.twins import twins
from teams import NAMES

CONTENT_VERSION = 1


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true", help="re-pull from the database first")
    args = parser.parse_args()

    frames = data.load(refresh=args.refresh)
    season = frames["season"].iloc[0]
    df = features.build_picks(frames)

    style, shares = style_findings(df)
    loyal = loyalty(df, frames["games"])
    timed, timing_profile = timing(df)
    twin = twins(df, shares, timing_profile)
    extra = extras(df)

    names = df.groupby("participant_id").name.first()
    people = []
    for pid in sorted(names.index):
        traits = strongest(style[pid])
        persona = _persona(traits, loyal[pid], timed[pid])
        cards = [
            _intro(extra[pid], persona),
            _loyalty(loyal[pid]),
            _style(traits, persona),
            _twin(twin[pid]),
            _timing(timed[pid]),
            _highlights(extra[pid]),
            _outro(persona, loyal[pid], timed[pid], twin[pid]),
        ]
        people.append({"participant_id": int(pid), "name": names[pid],
                       "content": {"version": CONTENT_VERSION, "persona": persona, "cards": cards}})

    _check(df, people, twin, frames)
    year = int(season.year)
    path = data.OUT / f"wrapped-{year}.json"
    _carry_over_commentary(path, people)
    through = int(df[df.result.isin(["win", "loss", "push"])].week.max())
    path.write_text(json.dumps({
        "season": year, "through_week": through,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "participants": people,
    }, indent=2, ensure_ascii=False), encoding="utf-8")

    summary = pd.DataFrame([{
        "name": p["name"], "record": extra[p["participant_id"]]["record"],
        "persona": p["content"]["persona"], "loyalty": loyal[p["participant_id"]]["tier"],
        "timing": timed[p["participant_id"]]["label"], "twin": twin[p["participant_id"]]["twin_name"],
        "nemesis": twin[p["participant_id"]]["nemesis_name"],
    } for p in people])
    print(f"Wrote {path} ({len(people)} participants, results through week {through})")
    try:
        summary.to_csv(data.OUT / f"summary-{year}.csv", index=False)
    except PermissionError:
        print(f"Couldn't update summary-{year}.csv: it's open in another program. Close it and rebuild.")
    for col in ("persona", "loyalty", "timing"):
        print(f"\n{col}: " + ", ".join(f"{k} {v}" for k, v in summary[col].value_counts().items()))


STRONG_LOYALTY = {"Die-Hard", "Division Devotee", "Conference Loyalist", "Grudge Holder"}


def _persona(traits: list, loyal: dict, timed: dict) -> str:
    """Strongest style trait; failing that a strong loyalty tier, then a standout timing habit."""
    if traits:
        return traits[0].label
    if loyal["tier"] in STRONG_LOYALTY:
        return loyal["tier"]
    if timed["labels"]:
        return timed["labels"][0]
    return "The Balanced Picker"


# --- Cards ---------------------------------------------------------------------------------
# Every card: kind, title, label, stat {value, caption} | None, bullets, chart | None, facts,
# commentary. The site renders these generically; `facts` is for commentary drafting only.

def _card(kind, title, label, stat, bullets, facts, chart=None) -> dict:
    return {"kind": kind, "title": title, "label": label, "stat": stat,
            "bullets": [b for b in bullets if b], "chart": chart, "facts": facts,
            "commentary": "", "commentary_draft": True}


def _bars(items) -> dict:
    return {"type": "bars", "items": items}


def _intro(x: dict, persona: str) -> dict:
    # No label: the page shows the persona as its own banner right above this card.
    return _card("intro", "Your Season", None,
                 {"value": x["record"], "caption": f"#{x['rank']} of {x['of']} in wins"},
                 [f"Best week: Week {x['best_week']['week']} ({_wins(x['best_week']['wins'])})",
                  f"Worst week: Week {x['worst_week']['week']} ({_wins(x['worst_week']['wins'])})",
                  f"Longest win streak: {x['longest_win_streak']} straight picks",
                  f"Longest losing streak: {x['longest_losing_streak']} straight picks"],
                 x)


def _wins(n: int) -> str:
    return f"{n} win{'s' if n != 1 else ''}"


def _loyalty(l: dict) -> dict:
    tier = l["tier"]
    return _card("loyalty", "Your Loyalty", tier, l["tier_stat"],
                 [f"You backed {l['distinct_teams']} different teams across {l['spread_picks']} spread picks",
                  f"Most backed: the {l['top_team_name']}, {l['top_team_count']} times ({l['top_team_record']})"
                  if tier != "Die-Hard" else f"Record when backing the {l['top_team_name']}: {l['top_team_record']}",
                  f"Favorite division: {l['top_division']} ({l['top_division_count']} picks)"
                  if tier != "Division Devotee" else None,
                  f"Your nemesis: you picked against the {l['nemesis_team_name']} {l['nemesis_count']} times"
                  if tier != "Grudge Holder" else None,
                  f"Longest run: you backed the {l['streak_team_name']} {l['streak_games']} games straight"
                  if l["streak_games"] >= 3 and tier != "Serial Monogamist" else None,
                  f"You backed the team with the better record {l['bandwagon_share']:.0%} of the time "
                  f"(league: {l['league_bandwagon_share']:.0%})"
                  if tier not in ("Bandwagoner", "Rescue Shelter") else None],
                 l, _bars([{"label": NAMES[t["team"]], "value": t["count"], "highlight": i == 0}
                           for i, t in enumerate(l["top_teams"])]))


def _style(traits: list, persona: str) -> dict:
    if not traits:
        return _card("style", "Your Pick Style", "The Balanced Picker", None,
                     ["No single habit stood out: you picked a little bit of everything"], {"traits": []})
    top = traits[0]
    return _card("style", "Your Pick Style", persona,
                 {"value": f"{top.facts['share']:.0%}", "caption": top.headline.split(" ", 1)[1]},
                 [f"League average: {top.facts['league_share']:.0%}"]
                 + [f"Also: {t.label}. {t.headline}" for t in traits[1:]],
                 {"traits": [{"label": t.label, "headline": t.headline, "p": round(t.p, 4)} | t.facts for t in traits]},
                 _bars([{"label": "You", "value": round(top.facts["share"] * 100), "highlight": True},
                        {"label": "League", "value": round(top.facts["league_share"] * 100)}]))


def _twin(t: dict) -> dict:
    return _card("twin", "Your Pick Twin", t["twin_name"],
                 {"value": str(t["twin_identical_picks"]), "caption": f"identical picks with {t['twin_name']}"},
                 [f"League average: {t['league_avg_identical']} identical picks with you",
                  f"Your nemesis: {t['nemesis_name']}, opposite sides on {t['nemesis_opposite_picks']} "
                  f"of the {t['nemesis_shared_games']} games you both picked",
                  f"Your style twin (picks the same way, not necessarily the same games): {t['style_twin_name']}"],
                 t)


def _timing(t: dict) -> dict:
    hrs = t["median_hrs_before_kickoff"]
    when = f"{hrs / 24:.1f} days" if hrs >= 48 else f"{hrs:.0f} hours"
    return _card("timing", "Your Pick Clock", t["label"],
                 {"value": when, "caption": "typical time between your pick and kickoff"},
                 [f"Most picks made: {t['favorite_block']}",
                  f"All picks in one sitting: {t['one_sitting_rate']:.0%} of weeks",
                  f"Picks made in the final hour before kickoff: {t['last_minute_share']:.0%}",
                  f"Changed your mind {t['flips']} time{'s' if t['flips'] != 1 else ''}" if t["flips"] else None],
                 t, _bars([{"label": b, "value": round(v * 100), "highlight": b == t["favorite_block"]}
                           for b, v in t["blocks"].items()]))


def _highlights(x: dict) -> dict:
    mvp, kryp, beat, lucky = x["mvp_team"], x["kryptonite_team"], x["bad_beat"], x["lucky_cover"]
    return _card("highlights", "Highlights & Lowlights", None, None, [
        f"MVP team: the {mvp['team_name']} went {mvp['record']} when you backed them" if mvp else None,
        f"Kryptonite: the {kryp['team_name']} went {kryp['record']} when you backed them"
        if kryp and kryp != mvp else None,
        f"Bad beat of the year: {beat['pick']} in Week {beat['week']} ({beat['score']}), missed by {beat['margin']:g}"
        if beat else None,
        f"Luckiest cover: {lucky['pick']} in Week {lucky['week']} ({lucky['score']}), by {lucky['margin']:g}"
        if lucky else None,
        f"If you'd faded every pick, you'd be {x['fade_yourself_record']}",
    ], x)


def _outro(persona: str, l: dict, t: dict, tw: dict) -> dict:
    labels = list(dict.fromkeys([persona, l["tier"], t["label"]]))   # persona may also be a tier
    return _card("outro", "That's a Wrap", persona, None,
                 labels + [f"Twin: {tw['twin_name']}"],
                 {"persona": persona, "loyalty": l["tier"], "timing": t["label"]})


# --- Checks --------------------------------------------------------------------------------

def _check(df: pd.DataFrame, people: list[dict], twin: dict, frames: dict) -> None:
    db_counts = frames["picks"].groupby("participant_id").size()
    assert (df.groupby("participant_id").size() == db_counts).all(), "pick counts differ from the database"
    assert not df[df.week.isin(features.IMPORTED_WEEKS)].timed.any(), "imported week leaked into timing"
    login = frames["participants"].set_index("id").auth0_id
    for pid, t in twin.items():
        for other in (t["twin_id"], t["nemesis_id"], t["style_twin_id"]):
            assert other != pid, f"{pid} paired with themselves"
            assert login[other] != login[pid], f"{pid} paired with an entry on the same login"
    for p in people:
        for card in p["content"]["cards"]:
            assert card["title"] and card["kind"], f"incomplete card for {p['name']}"


def _carry_over_commentary(path, people: list[dict]) -> None:
    if not path.exists():
        return
    old = {p["participant_id"]: p for p in json.loads(path.read_text(encoding="utf-8"))["participants"]}
    for p in people:
        prev = {c["kind"]: c for c in old.get(p["participant_id"], {}).get("content", {}).get("cards", [])}
        for card in p["content"]["cards"]:
            if card["kind"] in prev and prev[card["kind"]].get("commentary"):
                card["commentary"] = prev[card["kind"]]["commentary"]
                card["commentary_draft"] = prev[card["kind"]].get("commentary_draft", True)


if __name__ == "__main__":
    main()
