"""Build bbs_maps/: the data behind each species profile's survey map with a year slider.

Source: the BTO/JNCC/RSPB Breeding Bird Survey dataset (Massimino et al. 2025), release
"2025 (1994-2024 data)", doi:10.5281/zenodo.18598453 (CC BY-NC 4.0), in reference_data/raw/bbs/.

  bbs_maps/sites.json.gz  every surveyed site (a randomly chosen 1 km square, with any adjacent
                        square joined to it): centre, the years it was surveyed, and in which
                        of those years two squares were covered.
  bbs_maps/<code>.json.gz  for one species (BBS two-letter code, file-safe): every site-year
                        where it was counted, as {"key": gaps between successive keys
                        site * number of years + year (sorted), "count": counts in the same
                        order}. Gaps instead of keys, then gzip, keep the files small.

The count for a site-year is the larger of the early and late visits' totals, summed over
distance bands and transect sections, as for the BTO's trends. The app bins sites into
hexagons in the browser, on the same grid as GBIF's maps, and shows birds counted per
surveyed square over three-year windows. Only species in species_bbs_trends.json are built.

Run from the project folder, after build_bbs_trends.py:  python scripts/build_bbs_maps.py
"""
import gzip
import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
BBS = ROOT / "reference_data" / "raw" / "bbs"
OUT = ROOT / "bbs_maps"


def file_code(code):
    """BBS codes include '.' (e.g. 'B.' for Blackbird); make them safe as file names."""
    return re.sub(r"[^A-Za-z0-9]", "_", code)


def write(path, obj):
    # mtime=0 so rebuilding unchanged data gives identical files (no spurious git changes).
    path.write_bytes(gzip.compress(json.dumps(obj, separators=(",", ":")).encode(), 9, mtime=0))


def main():
    trends = json.loads((ROOT / "species_bbs_trends.json").read_text())["species"]
    wanted = {v["code"] for v in trends.values()}
    vis = pd.read_csv(BBS / "BBS_visit_dataset.csv", usecols=["year", "square", "parent_square", "visit"])
    vis["site"] = vis["parent_square"].fillna(vis["square"])
    effort = vis.groupby(["site", "year", "visit"])["square"].nunique().groupby(["site", "year"]).max()
    coords = pd.read_csv(BBS / "grid_square_coordinates_lookup.csv").set_index("square")
    years = list(range(int(vis["year"].min()), int(vis["year"].max()) + 1))
    sites = sorted(s for s in effort.index.get_level_values("site").unique() if s in coords.index)
    index = {s: i for i, s in enumerate(sites)}
    rows = []
    for s in sites:
        e = effort.loc[s]
        surveyed = sum(1 << (y - years[0]) for y in e.index)
        doubled = sum(1 << (y - years[0]) for y, v in e.items() if v > 1)
        rows.append([round(float(coords.at[s, "ETRS89Lat"]), 4), round(float(coords.at[s, "ETRS89Long"]), 4),
                     surveyed, doubled])
    OUT.mkdir(exist_ok=True)
    write(OUT / "sites.json.gz", {"years": years, "sites": rows})

    birds = pd.read_csv(BBS / "BBS_bird_dataset.csv")
    birds = birds[birds["species_code"].isin(wanted)]
    birds["n"] = birds[[c for c in birds.columns if c.startswith("section_")]].sum(axis=1)
    to_site = dict(zip(vis["square"], vis["site"]))
    birds["site"] = birds["square"].map(to_site).fillna(birds["square"])
    counts = (birds.groupby(["species_code", "site", "year", "visit"])["n"].sum()
              .groupby(["species_code", "site", "year"]).max())
    for old in OUT.glob("*.json*"):
        if not old.name.startswith("sites."):
            old.unlink()
    total = 0
    for code, c in counts.groupby(level=0):
        cells = sorted((index[site] * len(years) + int(year) - years[0], int(n))
                       for (_, site, year), n in c.items() if n > 0 and site in index)
        keys = [k for k, _ in cells]
        path = OUT / f"{file_code(code)}.json.gz"
        write(path, {"key": keys[:1] + [b - a for a, b in zip(keys, keys[1:])], "count": [n for _, n in cells]})
        total += path.stat().st_size
    print(f"Wrote {OUT.relative_to(ROOT)}/: {len(sites):,} sites, {counts.index.get_level_values(0).nunique()} "
          f"species, {total / 1e6:.1f} MB of species files "
          f"(sites.json.gz {(OUT / 'sites.json.gz').stat().st_size / 1e3:.0f} kB)")


if __name__ == "__main__":
    main()
