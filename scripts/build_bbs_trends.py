"""Build species_bbs_trends.json: UK breeding population changes from the Breeding Bird Survey.

Source: the BTO/JNCC/RSPB Breeding Bird Survey dataset (Massimino et al. 2025, Global Ecology
and Biogeography 34:e13943), population_changes.csv from the Zenodo release
"2025 (1994-2024 data)", https://doi.org/10.5281/zenodo.18598453 (CC BY-NC 4.0).
Download it with fetch_reference_data.py.

For each species in the dashboard's tables or recorded at the site, it writes the published
28-, 10- and 5-year changes in the smoothed UK index, with their 95% confidence limits and
significance. BBS names follow the IOC list, so species are matched as in
validate_species_tables.py (Latin name, then English name, then epithet + English name).
Species that the BBS withholds as sensitive are listed so the app can say why there's no trend.

It also rebuilds a yearly index for each species from the raw counts, following the method in
the dataset's metadata (Massimino et al. 2025): for each square (adjacent squares joined to
their parent, counted as two squares' worth of effort) and year, the larger of the early and
late visit counts, summed over distance bands and transect sections; squares surveyed in only
one year and squares where the species was never recorded are dropped, and zeros filled in
for surveyed years without it. A Poisson model of count against square and year, weighted by
how many 1 km squares each sampled square stands for in its region (stratification_lookup.csv),
gives the yearly index, which is then smoothed with a spline of 0.3 x the number of years in
degrees of freedom. It isn't the BTO's own code, so it's checked against the published changes
and the comparison is printed. The published changes are what the app shows as figures.

Run from the project folder:  python scripts/build_bbs_trends.py
"""
import json
import re
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.interpolate import make_smoothing_spline

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate_species_tables import build_lookup, match  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BBS = ROOT / "reference_data" / "raw" / "bbs"
OUT = ROOT / "species_bbs_trends.json"
PERIOD = re.compile(r"^(\d+)-year \((\d{4})-(\d{4})\) change$")
BASE_YEAR = 1995   # the published 28-year changes start here, so the index is 100 in 1995


class YearlyIndex:
    """Yearly UK index per species from the raw BBS counts (see the module docstring)."""

    def __init__(self):
        vis = pd.read_csv(BBS / "BBS_visit_dataset.csv", usecols=["year", "square", "parent_square", "visit"])
        vis["site"] = vis["parent_square"].fillna(vis["square"])
        effort = vis.groupby(["site", "year", "visit"])["square"].nunique().groupby(["site", "year"]).max()
        years_per_site = effort.reset_index().groupby("site")["year"].nunique()
        self.effort = effort[effort.index.get_level_values("site").isin(years_per_site[years_per_site > 1].index)]
        self.years = np.arange(int(vis["year"].min()), int(vis["year"].max()) + 1)
        to_site = dict(zip(vis["square"], vis["site"]))
        coords = pd.read_csv(BBS / "grid_square_coordinates_lookup.csv").set_index("square")
        strata = pd.read_csv(BBS / "stratification_lookup.csv").set_index(
            ["BBS_region", "Scottish_woodland", "English_upland"])["N_squares"]
        sites = self.effort.index.get_level_values("site").unique()
        stratum = {s: tuple(coords.loc[s, ["BBS_region", "Scottish_woodland", "English_upland"]])
                   for s in sites if s in coords.index}
        sampled = pd.Series(stratum).value_counts()
        self.weight = {s: strata.get(k, np.nan) / sampled[k] for s, k in stratum.items()}
        self.default_weight = float(np.nanmedian(list(self.weight.values())))
        birds = pd.read_csv(BBS / "BBS_bird_dataset.csv")
        birds["n"] = birds[[c for c in birds.columns if c.startswith("section_")]].sum(axis=1)
        birds["site"] = birds["square"].map(to_site).fillna(birds["square"])
        # Per site and year: the larger of the two visits' totals.
        self.counts = (birds.groupby(["species_code", "site", "year", "visit"])["n"].sum()
                       .groupby(["species_code", "site", "year"]).max())
        # Smoothing parameter giving 0.3 x n years degrees of freedom (depends only on the years).
        x = self.years.astype(float)
        lo, hi = -6.0, 6.0
        for _ in range(50):
            mid = (lo + hi) / 2
            dof = sum(make_smoothing_spline(x, np.eye(len(x))[k], lam=10 ** mid)(x)[k] for k in range(len(x)))
            lo, hi = (mid, hi) if dof > 0.3 * len(x) else (lo, mid)
        self.lam = 10 ** ((lo + hi) / 2)

    def __call__(self, code):
        if code not in self.counts.index.get_level_values(0):
            return None
        c = self.counts.loc[code]
        e = self.effort[self.effort.index.get_level_values("site").isin(c.index.get_level_values("site"))]
        df = e.rename("E").to_frame().join(c.rename("C")).fillna({"C": 0}).reset_index()
        site_ix = {s: k for k, s in enumerate(df["site"].unique())}
        year_ix = {y: k for k, y in enumerate(self.years)}
        i, y = df["site"].map(site_ix).to_numpy(), df["year"].map(year_ix).to_numpy()
        C, E = df["C"].to_numpy(float), df["E"].to_numpy(float)
        w = df["site"].map(self.weight).fillna(self.default_weight).to_numpy()
        a, b = np.ones(len(site_ix)), np.ones(len(self.years))
        for _ in range(300):  # maximum likelihood for count ~ site x year, by alternating updates
            a = np.bincount(i, C, len(a)) / np.maximum(np.bincount(i, E * b[y], len(a)), 1e-12)
            b = np.bincount(y, w * C, len(b)) / np.maximum(np.bincount(y, w * E * a[i], len(b)), 1e-12)
            b /= b[0]
        if not np.all(b > 0):
            return None
        smooth = np.exp(make_smoothing_spline(self.years.astype(float), np.log(b), lam=self.lam)(self.years))
        base = smooth[list(self.years).index(BASE_YEAR)]
        return {"years": [int(v) for v in self.years],
                "index": [round(float(v) / base * 100, 1) for v in b],
                "smooth": [round(float(v) / base * 100, 1) for v in smooth]}


def agrees(series, trends):
    """Keep a rebuilt index only if it tells the same story as the published changes: no period
    where it falls outside the published 95% range by more than 10% (as a ratio)."""
    sm = dict(zip(series["years"], series["smooth"]))
    for t in trends:
        if t["from"] not in sm or t["to"] not in sm:
            continue
        ours = 100 * (sm[t["to"]] / sm[t["from"]] - 1)
        outside = (t["lcl"] is not None and ours < t["lcl"]) or (t["ucl"] is not None and ours > t["ucl"])
        if outside and abs(np.log((100 + ours) / (100 + t["change"]))) > 0.1:
            return False
    return True


def main():
    changes = pd.read_csv(BBS / "population_changes.csv")
    sensitive = pd.read_csv(BBS / "list_of_sensitive_species.csv")
    status = pd.read_excel(ROOT / "UK_Birds_Generalized_Status.xlsx")
    diet = json.loads((ROOT / "species_diet.json").read_text())
    with sqlite3.connect(ROOT / "birds.db") as conn:
        site = dict(conn.execute("SELECT DISTINCT Sci_Name, Com_Name FROM detections").fetchall())

    names = dict(zip(status["Latin Name"], status["Common Name"]))
    for s in list(diet) + list(site):
        names.setdefault(s, site.get(s, ""))

    # Smoothed multi-year changes only; the 1-year change is unsmoothed and noisy.
    periods = []
    for col in changes.columns:
        m = PERIOD.match(col)
        if m and int(m.group(1)) > 1:
            periods.append((col[: -len(" change")], int(m.group(2)), int(m.group(3))))
    periods.sort(key=lambda p: p[1])

    yearly = YearlyIndex() if (BBS / "BBS_bird_dataset.csv").exists() else None
    if yearly is None:
        print("BBS_bird_dataset.csv not found: building the trends without yearly indices.")
    lookup = build_lookup(changes, "scientific_name", ["English_name"])
    sens_lookup = build_lookup(sensitive, "scientific_name", ["English_name"])
    species, withheld, disagree = {}, [], []
    for sci, com in sorted(names.items()):
        cands = [com, site.get(sci, "")]
        i, how = match(sci, cands, lookup)
        if i is None:
            if match(sci, cands, sens_lookup)[0] is not None:
                withheld.append(sci)
            continue
        row = changes.loc[i]
        trends = []
        for prefix, start, end in periods:
            if pd.isna(row[f"{prefix} change"]):
                continue
            # Species that were near-absent at the start (e.g. Little Egret) have an infinite
            # upper limit: stored as null.
            lim = {k: (int(row[f"{prefix} {k.upper()}"]) if pd.notna(row[f"{prefix} {k.upper()}"])
                       and abs(row[f"{prefix} {k.upper()}"]) != float("inf") else None) for k in ("lcl", "ucl")}
            trends.append({"from": start, "to": end, "change": int(row[f"{prefix} change"]), **lim,
                           "clear": bool(int(row[f"{prefix} stat_sig"]))})
        species[sci] = {"bbs_name": row["English_name"], "code": row["species_code"],
                        "squares": int(row["all-year sample"]),
                        "matched_by": how, "trends": trends}
        series = yearly(row["species_code"]) if yearly else None
        if series and agrees(series, trends):
            species[sci]["yearly"] = series
        elif series:
            disagree.append(row["English_name"])

    OUT.write_text(json.dumps({
        "source": "BTO/JNCC/RSPB Breeding Bird Survey, release 2025 (1994-2024 data); "
                  "Massimino et al. 2025; doi:10.5281/zenodo.18598453; CC BY-NC 4.0",
        "species": species, "withheld": sorted(withheld)}, separators=(",", ":"), sort_keys=True))
    here = [s for s in site if s in species]
    print(f"Wrote {OUT.relative_to(ROOT)}: {len(species)} species with trends "
          f"({len(here)} of {len(site)} recorded at the site), {len(withheld)} withheld as sensitive")
    diffs = []
    for v in species.values():
        if "yearly" in v:
            sm = dict(zip(v["yearly"]["years"], v["yearly"]["smooth"]))
            for t in v["trends"]:
                if t["from"] in sm and t["to"] in sm:
                    diffs.append(abs(100 * (sm[t["to"]] / sm[t["from"]] - 1) - t["change"]))
    if diffs:
        d = np.array(diffs)
        print(f"Rebuilt index vs published changes ({len(d)} comparisons): median difference "
              f"{np.median(d):.1f} points, 90% within {np.percentile(d, 90):.1f}, largest {d.max():.0f}")
    print("Yearly index left out (disagrees with the published changes):", disagree)
    print("Matched other than by Latin name:",
          {s: (v["bbs_name"], v["matched_by"]) for s, v in species.items() if v["matched_by"] != "Latin name"})


if __name__ == "__main__":
    main()
