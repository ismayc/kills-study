"""Write the README's results section from the output tables, so no number in
it is typed by hand. Replaces the text between <!-- gen:results --> and
<!-- /gen:results -->. --check fails if the README is out of date.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
README = ROOT / "README.md"
START, END = "<!-- gen:results -->", "<!-- /gen:results -->"
LEAGUE = {"nba": "NBA", "wnba": "WNBA"}
Q = {1: "Q1", 2: "Q2", 3: "Q3", 4: "Q4"}


def clock(period: int, secs: float, league: str, year: int) -> str:
    s = int(secs)
    name = Q.get(period, f"OT{period - 4}")
    return f"{s // 60}:{s % 60:02d} {name}"


def results() -> str:
    va = pl.read_csv(OUT / "validation.csv")
    su = pl.read_csv(OUT / "summary.csv")
    ls = pl.read_csv(OUT / "league_seasons.csv")
    rec = pl.read_csv(OUT / "records.csv")
    srec = pl.read_csv(OUT / "season_records.csv")
    lead = pl.read_csv(OUT / "leaders.csv")
    sens = pl.read_csv(OUT / "sensitivity.csv")
    pos = pl.read_csv(OUT / "period_position.csv")
    heave = {r["league"]: r for r in pl.read_csv(OUT / "heave_effect.csv").iter_rows(named=True)}
    fit = {r["league"]: r for r in pl.read_csv(OUT / "stop_fit.csv").iter_rows(named=True)}
    iv = pl.read_csv(OUT / "intervals.csv")
    ci = {(r["league"], r["quantity"], r["rank"]): r for r in iv.iter_rows(named=True)}

    def sv(lg: str, spec: str, seasons: str = "all") -> dict:
        return sens.filter((pl.col("league") == lg) & (pl.col("spec") == spec)
                           & (pl.col("seasons") == seasons)).row(0, named=True)
    v = va.group_by("league").agg(pl.col("games", "games_ok", "possessions").sum(),
                                  pl.col("points_captured").min().alias("worst"))
    vv = {r["league"]: r for r in v.iter_rows(named=True)}
    s = {r["league"]: r for r in su.iter_rows(named=True)}
    span = {lg: va.filter(pl.col("league") == lg).sort("year")["season"].to_list() for lg in LEAGUE}
    live = va.filter(pl.col("source") == "live")
    sc = pl.read_csv(OUT / "source_check.csv")
    lines = [
        f"Coverage: {vv['nba']['games']:,} NBA games ({span['nba'][0]} to {span['nba'][-1]}) and "
        f"{vv['wnba']['games']:,} WNBA games ({span['wnba'][0]} to {span['wnba'][-1]}), "
        f"{vv['nba']['possessions'] + vv['wnba']['possessions']:,} possessions, every "
        "game whose score passes the shared layer's checks "
        f"({vv['nba']['games_ok'] - vv['nba']['games'] + vv['wnba']['games_ok'] - vv['wnba']['games']} "
        "such games are missing from the possession sources). Possession points capture at least "
        f"{math.floor(min(vv['nba']['worst'], vv['wnba']['worst']) * 1e4) / 100:.2f}% of every "
        "season's points (rounded down, since it is a floor); the rest are "
        "free throws that belong to no possession (technicals, a period's first second). "
        "Every table is computed in Python and again in R. R starts from the same raw files "
        "as Python (the archive's downloads and the live builds as stored), not from anything "
        "Python wrote, and the two agree on every cell within 1e-9; bootstrap interval ends, "
        "which cannot match draw for draw, agree within a stated tolerance "
        "(`python/03_reconcile.py`).",
        "",
        "**Two possession sources.** "
        + " and ".join(f"{LEAGUE[r['league']]} {r['season']}" for r in live.iter_rows(named=True))
        + " are not in the pbpstats archive and come from playbyplay-study's live-feed builds, "
        "corrected two ways (empty end-of-period stubs dropped; each period-start possession "
        "given to the team that first shoots or turns it over). On the four seasons both "
        "sources cover, the corrected builds reproduce the archive's team kill rates:",
        "",
        "| Season | Builds | Offense agrees | League kills vs archive | Team kill-rate correlation | Mean team difference (per 100) | Largest team difference |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in sc.sort("league", "year", "corrected").iter_rows(named=True):
        lines.append(f"| {LEAGUE[r['league']]} {r['season']} | {'corrected' if r['corrected'] else 'as stored'} | "
                     f"{r['offense_agrees']:.2%} | {r['kills_diff']:+.2%} | {r['rate_corr']:.4f} | "
                     f"{r['rate_mean_diff']:+.3f} | {r['rate_max_abs_diff']:.3f} |")
    lines += [
        "",
        "Uncorrected, the builds would add about "
        f"{sc.filter(~pl.col('corrected'))['rate_mean_diff'].mean():.2f} kills per 100 to every team, "
        "a false jump in the newest seasons. Spread across teams is "
        f"{sc['rate_sd'].min():.2f} to {sc['rate_sd'].max():.2f} per 100, for scale.",
        "",
    ]
    ts = pl.read_csv(OUT / "team_seasons.csv")
    for r in live.iter_rows(named=True):
        lg, y = r["league"], r["year"]
        cur = ls.filter((pl.col("league") == lg) & (pl.col("year") == y)).row(0, named=True)
        prev = ls.filter((pl.col("league") == lg) & (pl.col("year") == y - 1)).row(0, named=True)
        pp = ts.filter((pl.col("league") == lg) & pl.col("year").is_in([y - 1, y])).group_by("year").agg(
            pl.col("opp_poss").sum(), pts=(pl.col("pts_allowed_per100") * pl.col("opp_poss") / 100).sum()
        ).sort("year").with_columns(per100=100 * pl.col("pts") / pl.col("opp_poss"))["per100"].to_list()
        bias = sc.filter(pl.col("corrected") & (pl.col("league") == lg))["rate_mean_diff"].abs().max()
        lines.append(
            f"- {LEAGUE[lg]} {r['season']}: kills per 100 went from {prev['kill_rate']:.2f} to "
            f"{cur['kill_rate']:.2f} ({cur['kill_rate'] - prev['kill_rate']:+.2f}), against a builder "
            f"difference of at most {bias:.3f} on the overlap seasons; points per 100 opponent "
            f"possessions went from {pp[0]:.1f} to {pp[1]:.1f}.")
    arch_va = va.filter(pl.col("source") == "archive")
    ordinal = {1: "largest", 2: "second largest", 3: "third largest", 4: "fourth largest",
               5: "fifth largest", 6: "sixth largest", 7: "seventh largest", 8: "eighth largest",
               9: "ninth largest", 10: "tenth largest"}

    def newest_move(lg: str) -> tuple[float, int, int]:
        # The newest season's change in league kill rate, its rank by size
        # among every season-to-season move in that league, and the move count.
        k = ls.filter(pl.col("league") == lg).sort("year")["kill_rate"].to_list()
        mv = [abs(k[i] - k[i - 1]) for i in range(1, len(k))]
        return k[-1] - k[-2], 1 + sum(m > mv[-1] for m in mv[:-1]), len(mv)

    moves = {lg: newest_move(lg) for lg in LEAGUE}
    teams = {y: ls.filter((pl.col("league") == "wnba") & (pl.col("year") == y))["teams"].item()
             for y in (2025, 2026)}
    lines += [
        "",
        "Those drops are large next to the builder difference. Next to ordinary change, they "
        "differ by league. From one archive season to the next, the league kill rate has moved "
        f"by up to {fit['nba']['max_season_change']:.2f} per 100 in the NBA and "
        f"{fit['wnba']['max_season_change']:.2f} in the WNBA (median moves "
        f"{fit['nba']['median_season_change']:.2f} and {fit['wnba']['median_season_change']:.2f}). "
        + " ".join(
            f"The {LEAGUE[lg]} drop ({moves[lg][0]:+.2f}) is the "
            f"{ordinal.get(moves[lg][1], f'number {moves[lg][1]} by size')} of the "
            f"{LEAGUE[lg]}'s {moves[lg][2]} season-to-season moves."
            for lg in LEAGUE)
        + f" WNBA 2026 also had {teams[2026]} teams, against {teams[2025]} in 2025, "
        "one possible factor in its drop that this study does not test.",
        "",
        "Stop order is less settled than rates in the newest seasons. On the overlap seasons, "
        "the corrected builds move the league-season streakiness z (section 1) away from the "
        "archive's: "
        + ", ".join(f"{LEAGUE[r['league']]} {r['season']} from {r['z_archive']:+.2f} to {r['z_live']:+.2f}"
                    for r in sc.filter(pl.col("corrected")).sort("league", "year").iter_rows(named=True))
        + ". So builder differences alone move a season's z by that much, and the newest "
        "seasons may carry more: the overlap seasons check the two builders against each other, "
        "not the newest seasons' period ends, and period-end handling moves z the most "
        "(section 1). Points also "
        "match less often there: "
        + " and ".join(f"{r['team_games_exact']:.1%} of {LEAGUE[r['league']]} {r['season']} team-games"
                       for r in live.iter_rows(named=True))
        + " have possession points equal to their scored points, against at least "
        # a floor, so rounded down (the 1e-9 keeps an exact value from flooring on float noise)
        + " and ".join(f"{math.floor(arch_va.filter(pl.col('league') == lg)['team_games_exact'].min() * 1e3 + 1e-9) / 10:.1f}%"
                       for lg in LEAGUE)
        + " in the archive seasons (NBA and WNBA, rounded down).",

        "",
        "### 1. What a kill measures beyond the stop rate",
        "",
        "Across team-seasons, the correlation between stop rate and kill rate is "
        f"{s['nba']['corr_stop_kill']:.3f} in the NBA and {s['wnba']['corr_stop_kill']:.3f} in "
        f"the WNBA: stop rate alone explains {s['nba']['r2_stop_kill']:.0%} and "
        f"{s['wnba']['r2_stop_kill']:.0%} of the variation in kill rate. With whole seasons "
        "resampled (team-seasons in a season share a league environment), the 95% intervals "
        f"for the correlation are {ci[('nba', 'corr_stop_kill', None)]['lo']:.3f} to "
        f"{ci[('nba', 'corr_stop_kill', None)]['hi']:.3f} and "
        f"{ci[('wnba', 'corr_stop_kill', None)]['lo']:.3f} to "
        f"{ci[('wnba', 'corr_stop_kill', None)]['hi']:.3f}.",
        "",
        "What stop rate leaves unexplained is about what the order of stops alone would "
        "produce. After a straight-line fit on stop rate, the variance left in team kill rates "
        f"is {fit['nba']['resid_var']:.4f} (NBA) and {fit['wnba']['resid_var']:.4f} (WNBA); the "
        "average variance a team-season's kill rate has from the random order of its own stops "
        f"is {fit['nba']['order_var_mean']:.4f} and {fit['wnba']['order_var_mean']:.4f}.",
        "",
        "The sharper test holds each game's stops fixed and asks whether they cluster: "
        "against every ordering of a game's own stops being equally likely, how many kills "
        "should a team have had? (This baseline already absorbs opponent strength, pace, and "
        "blowouts, because it keeps each game's stop count.)",
        "",
        "| League | Team-seasons | Kills | Excess over random order | 95% interval | z | Team-seasons with abs(z) > 1.96 |",
        "|---|---|---|---|---|---|---|",
    ]
    for lg in LEAGUE:
        r = s[lg]
        c = sv(lg, "carry")
        lines.append(f"| {LEAGUE[lg]} | {r['team_seasons']} | {r['kills']:,} | "
                     f"{r['excess_game']:+,.0f} ({r['excess_game'] / r['kills']:+.2%}) | "
                     f"{c['excess_lo']:+,.0f} to {c['excess_hi']:+,.0f} | "
                     f"{r['z_game']:+.2f} | {r['share_abs_z_over_1_96']:.1%} |")
    nseas = ls.filter(pl.col("league") == "nba")
    neg = nseas.filter(pl.col("z_game") < 0).height
    lines += [
        "",
        "The interval is the excess plus or minus 1.96 standard deviations of the "
        "random-order kill count; games are independent under that baseline, so the unit is "
        "the game.",
        "",
        f"About 5% of team-seasons would pass 1.96 by chance alone; "
        f"{s['nba']['share_abs_z_over_1_96']:.1%} and {s['wnba']['share_abs_z_over_1_96']:.1%} "
        "do. Under this definition, about as many team-seasons look streaky as chance alone "
        "gives, so no defense stands out for bunching its stops beyond what its own games' "
        "stop counts give in random order. The WNBA's pooled count is not distinguishable from random "
        f"order (z {s['wnba']['z_game']:+.2f}). The NBA's is slightly below it "
        f"(z {s['nba']['z_game']:+.2f}; {neg} of {nseas.height} seasons below zero), and its "
        "interval just reaches zero. Without the newest season, which comes from the second "
        f"possession source, the NBA excess is {sv('nba', 'carry', 'archive')['excess']:+,.0f} "
        f"({sv('nba', 'carry', 'archive')['excess_lo']:+,.0f} to "
        f"{sv('nba', 'carry', 'archive')['excess_hi']:+,.0f}), z "
        f"{sv('nba', 'carry', 'archive')['z']:+.2f}, and the WNBA's is "
        f"{sv('wnba', 'carry', 'archive')['excess']:+,.0f}, z {sv('wnba', 'carry', 'archive')['z']:+.2f}. "
        "The cause of the small NBA deficit is not tested here, and the next table shows it "
        "depends on how period ends are handled.",
        "",
        "**Period ends.** The random-order baseline treats every possession in a game as "
        "interchangeable. Period ends are not. Stop rate by a possession's place in its period "
        "(every season pooled; why the last two positions differ is not tested here: "
        "end-of-period heaves and quick shots taken to get the period's last possession are "
        "possible, unverified explanations):",
        "",
        "| League | First of period | Middle | Second to last | Last of period |",
        "|---|---|---|---|---|",
    ]
    for lg in LEAGUE:
        pr = {r["position"]: r["stop_rate"] for r in pos.filter(pl.col("league") == lg).iter_rows(named=True)}
        lines.append(f"| {LEAGUE[lg]} | {pr['first']:.1%} | {pr['middle']:.1%} | "
                     f"{pr['second_to_last']:.1%} | {pr['last']:.1%} |")
    spec_name = {"carry": "Published: streaks carry across periods; stops shuffled within the game",
                 "drop_last": "Each period's last possession dropped first; stops shuffled within the game",
                 "reset": "Streaks reset at each period; stops shuffled within the period"}
    lines += [
        "",
        "Two other reasonable definitions of the test, each with its own exact baseline "
        "(`python/08_robustness.py`), give different signs:",
        "",
        "| Definition | NBA excess | NBA z | WNBA excess | WNBA z |",
        "|---|---|---|---|---|",
    ]
    for sp in spec_name:
        a, b = sv("nba", sp), sv("wnba", sp)
        lines.append(f"| {spec_name[sp]} | {a['excess']:+,.0f} ({a['excess_share']:+.2%}) | {a['z']:+.2f} | "
                     f"{b['excess']:+,.0f} ({b['excess_share']:+.2%}) | {b['z']:+.2f} |")
    # a ceiling ("or less"), so rounded up to the shown 0.01% (the 1e-9 keeps an exact
    # value from rising on float noise)
    big = math.ceil(sens.filter(pl.col("seasons") == "all")["excess_share"].abs().max() * 1e4 - 1e-9) / 1e4
    nz = sens.filter((pl.col("league") == "nba") & (pl.col("seasons") == "all"))["z"]
    # the farthest any 95% interval end reaches, as a share of kills (excess_share's scale)
    reach = sens.filter(pl.col("seasons") == "all").select(
        (pl.max_horizontal(pl.col("excess_lo").abs(), pl.col("excess_hi").abs()) / pl.col("kills")).max()
    ).item()
    lines += [
        "",
        f"Under the {['two', 'three', 'four'][sens.filter(pl.col('seasons') == 'all')['spec'].n_unique() - 2]} definitions "
        f"tried, order changes a league's kill total by {big:.2%} or less (the 95% intervals "
        f"reach {reach:.2%}), so the effect is small whichever way period ends are handled: a "
        "kill rate is a stop rate in different units. Its sign and significance are not "
        "settled. The NBA z runs from "
        f"{nz.min():+.2f} to {nz.max():+.2f} depending on a choice about period ends that this "
        "data cannot settle. The published definition was fixed in advance; the other two were "
        "added after an outside review. Why the sign flips is not tested here.",
        "",
        "![Kill rate against stop rate](figures/fig1_kill_vs_stop_py.png)",
        "",
        "![Observed against random-order kills, by season](figures/fig2_streak_z_py.png)",
        "",
        "### 2. Best kill rates",
        "",
        "Kills per 100 opponent possessions, with a 95% interval from resampling that "
        "team-season's games; z is the same rate against that league-season's teams, and the "
        "last column is the team-season's own streakiness z (near zero means the kills came "
        "from the stop rate):",
        "",
    ]
    for lg in LEAGUE:
        t = lead.filter((pl.col("league") == lg) & (pl.col("ranked_by") == "kill_rate")).sort("rank").head(10)
        lines += [f"**{LEAGUE[lg]}**", "",
                  "| Rank | Season | Team | Kills per 100 | 95% interval | z in season | Stop rate | Streakiness z |",
                  "|---|---|---|---|---|---|---|---|"]
        for r in t.iter_rows(named=True):
            c = ci[(lg, "kill_rate", r["rank"])]
            lines.append(f"| {r['rank']} | {r['season']} | {r['team']} | {r['kill_rate']:.2f} | "
                         f"{c['lo']:.2f} to {c['hi']:.2f} | "
                         f"{r['kill_rate_z']:.2f} | {r['stop_rate']:.1%} | {r['z_game']:+.2f} |")
        lines.append("")
    top_iv = iv.filter(pl.col("quantity") == "kill_rate")
    n10 = lead.filter((pl.col("league") == "nba") & (pl.col("ranked_by") == "kill_rate")).sort("rank")
    y03 = ls.filter((pl.col("league") == "nba") & (pl.col("year") == 2003)).row(0, named=True)
    overlap = all(top_iv.filter(pl.col("league") == lg)["lo"].max()
                  < top_iv.filter(pl.col("league") == lg)["hi"].min() for lg in LEAGUE)
    lines += [
        ("Every top-10 interval overlaps every other in its league, so the order of the ranks "
         "is mostly noise: " if overlap else "Some top-10 intervals do not overlap, but most "
         "neighboring ranks are within noise: ") + "NBA ranks 2 to 10 run from "
        f"{n10['kill_rate'][1]:.2f} to {n10['kill_rate'][9]:.2f}, and stop order alone gives each "
        f"top-10 kill rate a standard deviation of {top_iv['order_sd'].min():.2f} to "
        f"{top_iv['order_sd'].max():.2f} per 100. Raw rates also favor high-stop eras: the NBA's "
        f"{y03['season']} league kill rate was {y03['kill_rate']:.2f}, against "
        f"{fit['nba']['pooled_kill_rate']:.2f} for every season pooled. Ranked against their own "
        "season instead (z in season):",
        "",
    ]
    for lg in LEAGUE:
        t = lead.filter((pl.col("league") == lg) & (pl.col("ranked_by") == "kill_rate_z")).sort("rank").head(5)
        lines += [f"**{LEAGUE[lg]}, within season**", "",
                  "| Rank | Season | Team | z in season | Kills per 100 | Stop rate | Streakiness z |",
                  "|---|---|---|---|---|---|---|"]
        for r in t.iter_rows(named=True):
            lines.append(f"| {r['rank']} | {r['season']} | {r['team']} | {r['kill_rate_z']:.2f} | "
                         f"{r['kill_rate']:.2f} | {r['stop_rate']:.1%} | {r['z_game']:+.2f} |")
        lines.append("")
    lines += [
        "**Each period's last possession.** Every possession counts, including each period's "
        "last possession (the study does not identify heaves). Dropping each period's last "
        "possession lowers team kill rates (per 100 of the possessions left) by "
        f"{heave['nba']['mean_drop']:.2f} on average in the NBA, with a spread of "
        f"{heave['nba']['sd_drop']:.2f} across teams (range {heave['nba']['min_drop']:+.2f} to "
        f"{heave['nba']['max_drop']:+.2f}), and by {heave['wnba']['mean_drop']:.2f} in the WNBA "
        f"(spread {heave['wnba']['sd_drop']:.2f}, range {heave['wnba']['min_drop']:+.2f} to "
        f"{heave['wnba']['max_drop']:+.2f}). Team rates with and without them correlate at "
        f"{heave['nba']['corr_rates']:.3f} and {heave['wnba']['corr_rates']:.3f}; "
        f"{heave['nba']['top10_kept']} and {heave['wnba']['top10_kept']} of each league's top 10 "
        "stay in the top 10, and "
        + ("the leader does not change in either league. "
           if heave["nba"]["leader_same"] and heave["wnba"]["leader_same"]
           else "the leader changes in at least one league. ")
        + "Those last possessions add kills roughly evenly across teams, not exactly evenly.",
        "",
    ]
    lines += ["### 3. The stop-streak record book", "",
              "Longest runs of opponent possessions without a point (a streak carries across "
              "quarters and ends at the final buzzer); the margin is the defense's when the "
              "streak began:", ""]
    for lg in LEAGUE:
        t = rec.filter(pl.col("league") == lg).sort("rank").head(10)
        lines += [f"**{LEAGUE[lg]}**", "",
                  "| Rank | Date | Defense | Opponent | Stops | From | To | Margin at start |",
                  "|---|---|---|---|---|---|---|---|"]
        for r in t.iter_rows(named=True):
            lines.append(f"| {r['rank']} | {r['game_date']} | {r['team']} | {r['opponent']} | "
                         f"{r['length']} | {clock(r['start_period'], r['start_clock'], lg, r['year'])} | "
                         f"{clock(r['end_period'], r['end_clock'], lg, r['year'])} | {r['margin_start']:+d} |")
        lines.append("")
    lines.append("The longest streak of every season: `output/season_records.csv`; the top 25 per "
                 "league: `output/records.csv`.")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    text = README.read_text()
    a, b = text.index(START) + len(START), text.index(END)
    new = text[:a] + "\n" + results() + "\n" + text[b:]
    if args.check:
        ok = new == text
        print("REPORT", "PASSED: README results match the outputs" if ok else
              "FAILED: README results are stale; run python/05_report.py")
        return 0 if ok else 1
    README.write_text(new)
    print("README results written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
