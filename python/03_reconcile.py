"""Python against R, every committed output, cell by cell.

R/kills.R starts from the same raw inputs as Python and reads nothing Python
wrote: the pbpstats archive's tar.xz files and playbyplay-study's live builds
as stored, and the shared prepared events and finals. It maps possessions,
assigns points, applies the live-build corrections, and recomputes every
table. Each pair must have the same rows (after sorting on its key columns)
and agree within 1e-9 on every computed numeric cell and exactly on every
text and integer cell; a missing value must be missing in both.

The one exception is a bootstrap interval endpoint (intervals.csv, lo and
hi): resampling cannot match across languages draw for draw, so those agree
within BOOT_TOL (0.005 for a correlation or R^2, 0.1 kills per 100 for a
kill rate; 10,000 draws each; about 5 Monte Carlo standard errors of the
difference for the widest kill-rate interval). Point estimates in that table agree within
1e-9 like every other cell. Exit status 1 on any difference.
"""
from __future__ import annotations

import sys
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
TOL = 1e-9
BOOT_TOL = {"corr_stop_kill": 0.005, "r2_stop_kill": 0.005, "kill_rate": 0.1}

PAIRS = {
    "validation": ["league", "year"],
    "team_seasons": ["league", "year", "team_id"],
    "league_seasons": ["league", "year"],
    "records": ["league", "rank"],
    "season_records": ["league", "year"],
    "leaders": ["ranked_by", "league", "rank"],
    "summary": ["league"],
    "perm_example": ["league", "season", "team", "kills"],
    "source_check": ["league", "year", "corrected"],
    "example_strip": ["seq_index"],
    "record_game": ["ord"],
    "period_position": ["league", "position"],
    "sensitivity": ["league", "spec", "seasons"],
    "heave_effect": ["league"],
    "stop_fit": ["league"],
    "intervals": ["league", "quantity", "rank"],
}


def compare(name: str, keys: list[str]) -> list[str]:
    py = pl.read_csv(OUT / f"{name}.csv", infer_schema_length=None)
    r = pl.read_csv(OUT / f"{name}_r.csv", infer_schema_length=None, null_values=["NA"])
    if py.columns != r.columns:
        return [f"{name}: columns differ: {py.columns} vs {r.columns}"]
    if py.height != r.height:
        return [f"{name}: {py.height} rows vs {r.height}"]
    py = py.sort(keys, nulls_last=True)
    r = r.sort(keys, nulls_last=True)
    fails = []
    for c in py.columns:
        a, b = py[c], r[c]
        if (a.is_null() != b.is_null()).any():
            fails.append(f"{name}.{c}: missing in one language only")
            continue
        if name == "intervals" and c in ("lo", "hi"):
            tol = py["quantity"].replace_strict(BOOT_TOL, return_dtype=pl.Float64)
            d = (a - b).abs()
            if (d > tol).any():
                fails.append(f"{name}.{c}: bootstrap endpoint off by up to {d.max():.3g}")
            continue
        if a.dtype.is_float() or b.dtype.is_float():
            d = (a.cast(pl.Float64) - b.cast(pl.Float64)).abs().max()
            if d is not None and d > TOL:
                fails.append(f"{name}.{c}: max difference {d:.3g}")
        # R writes TRUE/FALSE where polars writes true/false
        elif not (a.cast(pl.Utf8).str.to_lowercase()
                  == b.cast(pl.Utf8).str.to_lowercase()).fill_null(True).all():
            fails.append(f"{name}.{c}: values differ")
    return fails


def main() -> int:
    fails = []
    cells = 0
    for name, keys in PAIRS.items():
        fails += compare(name, keys)
        df = pl.read_csv(OUT / f"{name}.csv")
        cells += df.height * df.width
    for f in fails:
        print("FAIL", f)
    print("RECONCILE", "FAILED" if fails else
          f"PASSED: {len(PAIRS)} tables, {cells:,} cells (bootstrap endpoints within "
          f"{BOOT_TOL['corr_stop_kill']} for r and R^2, {BOOT_TOL['kill_rate']} for kill rates)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
