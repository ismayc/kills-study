"""How much the streakiness verdict depends on period ends and on the newest
seasons, and intervals for the headline numbers. Definitions in python/lib.py.
Added November 28, 2026, after an outside review (findings KS-2, KS-3, KS-5,
KS-6, and KS-8).

Possession position in a period: each game's possessions in a period, in
game order, are classed as "last" (the period's final possession; heaves
are not identified), "second_to_last", "first", or "middle", in that order of precedence.

Three definitions of the random-order test, each with the exact baseline of
lib.expected_kills_perm on its own sequences:
  carry       the published test: one sequence per defense and game, streaks
              carry across periods, stops permuted within the game
  drop_last   the same, with each period's last possession removed first
  reset       one sequence per defense, game, and period: streaks reset at
              each period break, stops permuted within the period

Writes (committed):
  output/period_position.csv  per league and position class: possessions,
                              stops, stop_rate (every season pooled)
  output/sensitivity.csv      per league, definition, and season set ("all",
                              or "archive", which leaves out the two
                              live-build seasons): possessions, kills, the
                              random-order expectation and variance, excess,
                              excess_share, z, a 95% interval for the excess
                              (excess +/- 1.96 sd; games are independent under
                              the baseline, so the unit is the game), and the
                              number of league-seasons with z under zero
  output/heave_effect.csv     per league: what dropping each period's last
                              possession does to team-season kill rates
                              (kills per 100 of the possessions that remain):
                              the mean, sd, and range of the drop, the
                              correlation of the two rates, how many of the
                              top 10 stay in the top 10, and the leader
  output/stop_fit.csv         per league: the correlation and R^2 of kill
                              rate on stop rate (as in summary.csv), the
                              residual variance after a straight-line fit, the
                              mean variance a team-season's kill rate has from
                              stop order alone (var_game / opp_poss^2, per 100
                              squared), the pooled kill rate, and the largest
                              and median absolute change in league kill rate
                              from one archive season to the next
  output/intervals.csv        bootstrap 95% percentile intervals: the
                              correlation and R^2 (league-seasons resampled
                              within each league, 10,000 draws), and each top-10
                              kill rate (that team-season's games resampled,
                              10,000 draws), with the stop-order-only sd of
                              each top-10 kill rate

R/kills.R writes an _r twin of each; python/03_reconcile.py compares them,
exactly for every computed cell and within a stated tolerance for bootstrap
endpoints (resampling cannot match draw for draw across languages).
--check rebuilds the deterministic tables and fails on any difference; the
bootstrap endpoints must sit within the reconcile tolerance of the
committed ones.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib  # noqa: E402

POSS = lib.ROOT / "data" / "possessions"
OUT = lib.ROOT / "output"
Z = 1.959963984540054
B = 10000
SEED = 20261128
SPECS = {"carry": ["gameId", "dfn"], "drop_last": ["gameId", "dfn"],
         "reset": ["gameId", "dfn", "period"]}
POSITIONS = ["first", "middle", "second_to_last", "last"]
# Bootstrap endpoint tolerance for --check and the reconcile, per quantity.
BOOT_TOL = {"corr_stop_kill": 0.005, "r2_stop_kill": 0.005, "kill_rate": 0.1}


def classed(league: str, year: int) -> pl.DataFrame:
    """Possessions with stop and position class, sorted in game order."""
    p = (pl.read_parquet(POSS / f"{league}_{year}.parquet").filter(pl.col("abbr_ok"))
           .sort("gameId", "ord"))
    p = p.with_columns(r=pl.col("ord") - pl.col("ord").min().over("gameId", "period"),
                       m=pl.len().over("gameId", "period"))
    pos = (pl.when(pl.col("r") == pl.col("m") - 1).then(pl.lit("last"))
             .when(pl.col("r") == pl.col("m") - 2).then(pl.lit("second_to_last"))
             .when(pl.col("r") == 0).then(pl.lit("first"))
             .otherwise(pl.lit("middle")))
    return p.with_columns(pos=pos, stop=(pl.col("pts") == 0).cast(pl.Int32)).drop("r", "m")


def sequences(p: pl.DataFrame, keys: list[str]) -> pl.DataFrame:
    """One row per sequence: keys, n, stops, kills (floor(run / 3) summed)."""
    s = p.sort(keys + ["ord"]).with_columns(brk=(pl.col("stop") == 0).cum_sum().over(keys))
    k = (s.filter(pl.col("stop") == 1).group_by(keys + ["brk"]).agg(L=pl.len())
          .group_by(keys).agg(kills=(pl.col("L") // 3).sum()))
    n = s.group_by(keys).agg(n=pl.len(), stops=pl.col("stop").sum())
    return n.join(k, on=keys, how="left").with_columns(pl.col("kills").fill_null(0))


def with_perm(seq: pl.DataFrame) -> pl.DataFrame:
    ns = seq.select("n", "stops").unique()
    mv = [lib.expected_kills_perm(int(n), int(s)) for n, s in ns.iter_rows()]
    ns = ns.with_columns(e=pl.Series([m for m, _ in mv]), v=pl.Series([v for _, v in mv]))
    return seq.join(ns, on=["n", "stops"], how="left")


def season(league: str, year: int) -> dict[str, pl.DataFrame]:
    p = classed(league, year)
    pos = p.group_by("pos").agg(possessions=pl.len(), stops=pl.col("stop").sum())
    team = []
    for spec, keys in SPECS.items():
        q = p.filter(pl.col("pos") != "last") if spec == "drop_last" else p
        sq = with_perm(sequences(q, keys))
        team.append(sq.group_by("dfn").agg(n=pl.col("n").sum(), stops=pl.col("stops").sum(),
                                            kills=pl.col("kills").sum(), e=pl.col("e").sum(),
                                            v=pl.col("v").sum())
                    .with_columns(spec=pl.lit(spec)))
    games = sequences(p, ["gameId", "dfn"]).select("dfn", "gameId", "n", "kills")
    lit = dict(league=pl.lit(league), year=pl.lit(year), source=pl.lit(lib.source(league, year)))
    return {"pos": pos.with_columns(**lit), "team": pl.concat(team).with_columns(**lit),
            "games": games.with_columns(**lit)}


def sensitivity(team: pl.DataFrame) -> pl.DataFrame:
    rows = []
    for (lg, spec), x in team.group_by("league", "spec", maintain_order=True):
        for which in ("all", "archive"):
            y = x if which == "all" else x.filter(pl.col("source") == "archive")
            k, e, v = float(y["kills"].sum()), float(y["e"].sum()), float(y["v"].sum())
            zs = (y.group_by("year").agg(pl.col("kills", "e", "v").sum())
                   .with_columns(z=(pl.col("kills") - pl.col("e")) / pl.col("v").sqrt()))
            rows.append({"league": lg, "spec": spec, "seasons": which,
                         "n_seasons": zs.height, "possessions": int(y["n"].sum()),
                         "kills": int(k), "expected": e, "variance": v, "excess": k - e,
                         "excess_share": (k - e) / k, "z": (k - e) / math.sqrt(v),
                         "excess_lo": k - e - Z * math.sqrt(v), "excess_hi": k - e + Z * math.sqrt(v),
                         "seasons_below_zero": int((zs["z"] < 0).sum())})
    return pl.DataFrame(rows).sort("league", "spec", "seasons")


def heave_effect(team: pl.DataFrame, ts: pl.DataFrame) -> pl.DataFrame:
    a = team.filter(pl.col("spec") == "carry").select("league", "year", team_id="dfn",
                                                     kr=100 * pl.col("kills") / pl.col("n"))
    b = team.filter(pl.col("spec") == "drop_last").select("league", "year", team_id="dfn",
                                                         kr_drop=100 * pl.col("kills") / pl.col("n"))
    j = (a.join(b, on=["league", "year", "team_id"])
          .join(ts.select("league", "year", "team_id", "season", "team"), on=["league", "year", "team_id"])
          .with_columns(drop=pl.col("kr") - pl.col("kr_drop")))
    rows = []
    for lg in lib.YEARS:
        x = j.filter(pl.col("league") == lg)
        top = x.sort(["kr", "year", "team_id"], descending=[True, False, False])
        top_d = x.sort(["kr_drop", "year", "team_id"], descending=[True, False, False])
        t0 = set(top.head(10).select("year", "team_id").rows())
        t1 = set(top_d.head(10).select("year", "team_id").rows())
        l0, l1 = top.row(0, named=True), top_d.row(0, named=True)
        rows.append({"league": lg, "team_seasons": x.height, "mean_drop": float(x["drop"].mean()),
                     "sd_drop": float(x["drop"].std()), "min_drop": float(x["drop"].min()),
                     "max_drop": float(x["drop"].max()),
                     "corr_rates": float(np.corrcoef(x["kr"].to_numpy(), x["kr_drop"].to_numpy())[0, 1]),
                     "sd_rate": float(x["kr"].std()), "top10_kept": len(t0 & t1),
                     "leader_season": l1["season"], "leader_team": l1["team"],
                     "leader_same": (l0["year"], l0["team_id"]) == (l1["year"], l1["team_id"])})
    return pl.DataFrame(rows)


def stop_fit(ts: pl.DataFrame, ls: pl.DataFrame) -> pl.DataFrame:
    rows = []
    for lg in lib.YEARS:
        x = ts.filter(pl.col("league") == lg)
        sr, kr = x["stop_rate"].to_numpy(), x["kill_rate"].to_numpy()
        r = float(np.corrcoef(sr, kr)[0, 1])
        slope, icept = np.polyfit(sr, kr, 1)
        res = kr - (icept + slope * sr)
        order_var = (1e4 * x["var_game"] / x["opp_poss"] ** 2).mean()
        sea = ls.filter((pl.col("league") == lg)).sort("year")
        arch = sea.filter(~pl.struct("league", "year").map_elements(
            lambda s: lib.source(s["league"], s["year"]) == "live", return_dtype=pl.Boolean))
        ch = np.abs(np.diff(arch["kill_rate"].to_numpy()))
        rows.append({"league": lg, "corr_stop_kill": r, "r2_stop_kill": r * r,
                     "resid_var": float(np.var(res, ddof=1)), "order_var_mean": float(order_var),
                     "pooled_kill_rate": 100 * float(x["kills"].sum()) / float(x["opp_poss"].sum()),
                     "max_season_change": float(ch.max()), "median_season_change": float(np.median(ch))})
    return pl.DataFrame(rows)


def intervals(ts: pl.DataFrame, games: pl.DataFrame, lead: pl.DataFrame) -> pl.DataFrame:
    rng = np.random.default_rng(SEED)
    rows = []
    for lg in lib.YEARS:
        x = ts.filter(pl.col("league") == lg)
        yrs = np.array(sorted(x["year"].unique().to_list()))
        by = {y: (x.filter(pl.col("year") == y)["stop_rate"].to_numpy(),
                  x.filter(pl.col("year") == y)["kill_rate"].to_numpy()) for y in yrs}
        rs = np.empty(B)
        for b in range(B):
            pick = rng.choice(yrs, size=len(yrs), replace=True)
            sr = np.concatenate([by[y][0] for y in pick])
            kr = np.concatenate([by[y][1] for y in pick])
            rs[b] = np.corrcoef(sr, kr)[0, 1]
        r = float(np.corrcoef(x["stop_rate"].to_numpy(), x["kill_rate"].to_numpy())[0, 1])
        lo, hi = np.quantile(rs, [0.025, 0.975])
        base = {"league": lg, "rank": None, "season": None, "team": None, "order_sd": None,
                "unit": "league-season", "resamples": B}
        rows.append({**base, "quantity": "corr_stop_kill", "estimate": r, "lo": float(lo), "hi": float(hi)})
        lo2, hi2 = np.quantile(rs ** 2, [0.025, 0.975])
        rows.append({**base, "quantity": "r2_stop_kill", "estimate": r * r, "lo": float(lo2), "hi": float(hi2)})
        top = lead.filter((pl.col("league") == lg) & (pl.col("ranked_by") == "kill_rate")).sort("rank").head(10)
        for t in top.iter_rows(named=True):
            row = x.filter((pl.col("season") == t["season"]) & (pl.col("team") == t["team"])).row(0, named=True)
            g = games.filter((pl.col("league") == lg) & (pl.col("year") == row["year"])
                             & (pl.col("dfn") == row["team_id"])).sort("gameId")
            n, k = g["n"].to_numpy(), g["kills"].to_numpy()
            idx = rng.integers(0, len(n), size=(B, len(n)))
            rate = 100 * k[idx].sum(axis=1) / n[idx].sum(axis=1)
            lo, hi = np.quantile(rate, [0.025, 0.975])
            rows.append({"league": lg, "rank": t["rank"], "season": t["season"], "team": t["team"],
                         "order_sd": 100 * math.sqrt(row["var_game"]) / row["opp_poss"],
                         "unit": "game", "resamples": B, "quantity": "kill_rate",
                         "estimate": row["kill_rate"], "lo": float(lo), "hi": float(hi)})
    cols = ["league", "quantity", "rank", "season", "team", "estimate", "lo", "hi", "order_sd",
            "unit", "resamples"]
    return pl.DataFrame(rows, schema_overrides={"rank": pl.Int64, "season": pl.Utf8, "team": pl.Utf8,
                                                "order_sd": pl.Float64}).select(cols)


def compute() -> dict[str, pl.DataFrame]:
    parts = [season(lg, y) for lg, ys in lib.YEARS.items() for y in ys]
    pos = (pl.concat([d["pos"] for d in parts]).group_by("league", "pos")
             .agg(pl.col("possessions", "stops").sum())
             .with_columns(stop_rate=pl.col("stops") / pl.col("possessions"),
                           o=pl.col("pos").replace_strict({p: i for i, p in enumerate(POSITIONS)},
                                                          return_dtype=pl.Int32))
             .sort("league", "o").drop("o").rename({"pos": "position"}))
    team = pl.concat([d["team"] for d in parts])
    games = pl.concat([d["games"] for d in parts])
    ts = pl.read_csv(OUT / "team_seasons.csv")
    ls = pl.read_csv(OUT / "league_seasons.csv")
    lead = pl.read_csv(OUT / "leaders.csv")
    r12 = lambda df: df.with_columns(pl.col(pl.Float64).round(12))  # noqa: E731
    return {"period_position": r12(pos), "sensitivity": r12(sensitivity(team)),
            "heave_effect": r12(heave_effect(team, ts)), "stop_fit": r12(stop_fit(ts, ls)),
            "intervals": r12(intervals(ts, games, lead))}


def boot_close(new: pl.DataFrame, old: pl.DataFrame) -> bool:
    """intervals.csv: estimates and order_sd exact, endpoints within BOOT_TOL."""
    keys = ["league", "quantity", "rank"]
    if new.height != old.height or new.columns != old.columns:
        return False
    j = new.join(old, on=keys, suffix="_o", nulls_equal=True)
    if j.height != new.height:
        return False
    for c in ("estimate", "order_sd"):
        d = (j[c] - j[c + "_o"]).abs().max()
        if d is not None and d > 1e-9:
            return False
    tol = j["quantity"].replace_strict(BOOT_TOL, return_dtype=pl.Float64)
    return bool((((j["lo"] - j["lo_o"]).abs() <= tol) & ((j["hi"] - j["hi_o"]).abs() <= tol)).all())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    res = compute()
    if args.check:
        fails = []
        for n, df in res.items():
            old = pl.read_csv(OUT / f"{n}.csv", schema_overrides=df.schema)
            ok = boot_close(df, old) if n == "intervals" else lib.frames_match(df, old)
            if not ok:
                fails.append(f"{n}.csv differs from a fresh build")
        for f in fails:
            print("FAIL", f)
        print("ROBUSTNESS", "FAILED" if fails else
              f"PASSED: {', '.join(f'{n} {df.height} rows' for n, df in res.items())}")
        return 1 if fails else 0
    for n, df in res.items():
        df.write_csv(OUT / f"{n}.csv")
    with pl.Config(tbl_rows=40, tbl_width_chars=240, tbl_cols=20):
        for n, df in res.items():
            print(n)
            print(df)
    return 0


if __name__ == "__main__":
    sys.exit(main())
