"""Check the dashboard's species lookup tables against published datasets.

Compares UK_Birds_Generalized_Status.xlsx (UK status) and species_diet.json (diet)
with:
  - AVONET (Tobias et al. 2022, Ecology Letters 25:581-597): diet ("trophic niche")
    and migration (1 sedentary, 2 partial, 3 migratory). Global, eBird taxonomy.
  - BOU British List (Feb 2026, AviList taxonomy): whether a species is on the
    official British List (Categories A-C), whether it's introduced (Category C
    only), and whether it's a BBRC rarity (Codes "†").
  - Birds of Conservation Concern 5 (Stanbury et al. 2021): Red/Amber/Green.

It never edits the tables: it writes reference_data/species_validation.csv for review.
Raw downloads live in reference_data/raw/ (not in git); see fetch_reference_data.py.

Run from the project folder:  python scripts/validate_species_tables.py
"""
import json
import re
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "reference_data" / "raw"
OUT = ROOT / "reference_data" / "species_validation.csv"
TRAITS = ROOT / "species_traits.json"   # used by the dashboard: habitat group, lifestyle and AVONET diet

# AVONET trophic niche -> the dashboard's diet categories. The dashboard uses AVONET's own
# niche names, with terrestrial and aquatic herbivores combined.
NICHE_TO_DIET = {
    "Invertivore": "Invertivore", "Granivore": "Granivore", "Frugivore": "Frugivore",
    "Omnivore": "Omnivore", "Vertivore": "Vertivore", "Scavenger": "Scavenger",
    "Aquatic predator": "Aquatic predator", "Nectarivore": "Nectarivore",
    "Herbivore terrestrial": "Herbivore", "Herbivore aquatic": "Herbivore",
}
MIGRATION = {1: "sedentary", 2: "partially migratory", 3: "migratory"}


def norm(name):
    """Lower-case, single-spaced, without punctuation, for matching names across lists."""
    return re.sub(r"[^a-z ]", "", re.sub(r"[-']", " ", str(name).lower())).strip()


def build_lookup(df, sci_col, name_cols):
    """Index a dataset's rows by scientific name, by every English name, and by
    (species epithet, last word of an English name) for genus changes."""
    by_sci = {norm(s): i for i, s in df[sci_col].items() if pd.notna(s)}
    by_name, by_epithet = {}, {}
    for col in name_cols:
        for i, n in df[col].items():
            if pd.notna(n):
                by_name.setdefault(norm(n), i)
                sci = df.at[i, sci_col]
                if pd.notna(sci) and norm(n).split():
                    by_epithet.setdefault((norm(sci).split()[-1], norm(n).split()[-1]), i)
    return by_sci, by_name, by_epithet


def match(sci, names, lookup):
    """Row index for a species: exact Latin name, then any English name, then the same
    species epithet with the same main English word (e.g. Corvus/Coloeus monedula, Jackdaw)."""
    by_sci, by_name, by_epithet = lookup
    if norm(sci) in by_sci:
        return by_sci[norm(sci)], "Latin name"
    for n in names:
        if n and norm(n) in by_name:
            return by_name[norm(n)], "English name"
    for n in names:
        if n and norm(n).split() and norm(sci).split():
            key = (norm(sci).split()[-1], norm(n).split()[-1])
            if key in by_epithet:
                return by_epithet[key], "epithet + English name"
    return None, ""


def main():
    status = pd.read_excel(ROOT / "UK_Birds_Generalized_Status.xlsx")
    diet = json.loads((ROOT / "species_diet.json").read_text())
    with sqlite3.connect(ROOT / "birds.db") as conn:
        site = dict(conn.execute("SELECT DISTINCT Sci_Name, Com_Name FROM detections").fetchall())

    # Every species in either table, or recorded at the site.
    rows = {s: {"Latin name": s, "Common name": c} for s, c in zip(status["Latin Name"], status["Common Name"])}
    for s in list(diet) + list(site):
        rows.setdefault(s, {"Latin name": s, "Common name": site.get(s, "")})
    species = pd.DataFrame(rows.values())
    species["Recorded here"] = species["Latin name"].isin(site)
    species["BirdNET name"] = species["Latin name"].map(site).fillna("")
    species["Your status"] = species["Latin name"].map(dict(zip(status["Latin Name"], status["Status"]))).fillna("")
    species["Your diet"] = species["Latin name"].map(diet).fillna("")

    # AVONET: eBird sheet first (BirdNET uses eBird names), then BirdLife and BirdTree.
    av_frames = []
    for sheet, col in (("AVONET2_eBird", "Species2"), ("AVONET1_BirdLife", "Species1"), ("AVONET3_BirdTree", "Species3")):
        av = pd.read_excel(RAW / "avonet_dataset1.xlsx", sheet_name=sheet)
        av_frames.append((sheet, av, {norm(s): i for i, s in av[col].items()}))
    bou = pd.read_excel(RAW / "bou_british_list.xlsx", sheet_name="British List Categories A-C", dtype=str)
    bou_lookup = build_lookup(bou, "Scientific name",
                              ["British (English) vernacular name", "AviList international English name"])
    bocc = pd.read_excel(RAW / "bocc5_species.xlsx", dtype=str)
    bocc.columns = [str(c).strip() for c in bocc.columns]
    bocc_sci_col = [c for c in bocc.columns if "scientific" in c.lower()][0]
    bocc_name_cols = [c for c in bocc.columns if "common" in c.lower() or "publication species" in c.lower()]
    bocc_result_col = [c for c in bocc.columns if c.startswith("BoCC5 assessment")][0]
    bocc_habitat_col = [c for c in bocc.columns if c.startswith("Breeding habitat")][0]
    bocc_lookup = build_lookup(bocc, bocc_sci_col, bocc_name_cols)

    out = []
    for r in species.to_dict("records"):
        names = [r["Common name"], r["BirdNET name"]]
        # AVONET
        niche = migration = av_match = lifestyle = ""
        for sheet, av, idx in av_frames:
            if norm(r["Latin name"]) in idx:
                row = av.loc[idx[norm(r["Latin name"])]]
                niche, migration, av_match = row["Trophic.Niche"], row["Migration"], sheet.split("_")[1]
                lifestyle = row["Primary.Lifestyle"] if pd.notna(row["Primary.Lifestyle"]) else ""
                break
        # BOU
        i, how = match(r["Latin name"], names, bou_lookup)
        bou_cat = bou.at[i, "Category"] if i is not None else ""
        codes = str(bou.at[i, "Codes"]) if i is not None else ""
        bbrc = "†" in codes
        # BoCC5
        j, _ = match(r["Latin name"], names, bocc_lookup)
        bocc5 = str(bocc.at[j, bocc_result_col]).strip() if j is not None else ""
        habitat = str(bocc.at[j, bocc_habitat_col]).strip() if j is not None else ""

        # Status checks (flags for review, not verdicts)
        flags = []
        st = r["Your status"]
        on_list = i is not None
        cat = str(bou_cat)
        if st and st not in ("False Positive", "Other") and not on_list:
            flags.append("not on the British List (Categories A-C)")
        if on_list and bbrc and st and st != "Rare vagrant":
            flags.append(f"BBRC rarity, but listed as {st}")
        if on_list and st == "Rare vagrant" and not bbrc:
            flags.append("listed as Rare vagrant but not a BBRC rarity (scarce or regular?)")
        if on_list and "C" in cat and "A" not in cat and "B" not in cat and st != "Introduced species":
            flags.append(f"BOU Category {cat} (introduced), listed as {st or 'nothing'}")
        if st == "Introduced species" and on_list and "A" in cat:
            flags.append(f"listed as Introduced but BOU Category {cat} includes wild birds (A)")
        try:
            m = int(float(migration))
        except (TypeError, ValueError):
            m = None
        # AVONET's migration describes the whole world range (Robin and Wren count as
        # migratory because northern birds move), so this is only a prompt, kept apart.
        glance = ""
        if st == "Resident" and m == 3:
            glance = "Resident here, but migratory across its world range (AVONET): check it isn't a winter or summer visitor"
        if st in ("Summer visitor", "Winter visitor", "Passage migrant") and m == 1:
            glance = f"{st} here, but sedentary across its world range (AVONET): check"

        suggested = NICHE_TO_DIET.get(niche, "")
        if not r["Your diet"]:
            diet_check = f"missing; AVONET suggests {suggested}" if suggested else ("missing; AVONET: " + str(niche) if niche else "missing; no AVONET match")
        elif suggested and suggested != r["Your diet"]:
            diet_check = f"differs: AVONET {niche} -> {suggested}"
        elif suggested:
            diet_check = "agrees"
        else:
            diet_check = "no AVONET match" if not niche else f"AVONET {niche} (no matching category)"

        out.append({
            **r, "BOU category": cat, "BOU match": how, "BBRC rarity": "yes" if bbrc else "",
            "AVONET migration": MIGRATION.get(m, ""), "AVONET trophic niche": niche, "AVONET sheet": av_match,
            "Suggested diet": suggested, "Diet check": diet_check, "BoCC5": bocc5,
            "BoCC5 breeding habitat": habitat, "AVONET lifestyle": lifestyle,
            "Status check": "; ".join(flags) if flags else ("agrees" if st else ""),
            "Worth a glance": glance,
        })

    report = pd.DataFrame(out).sort_values(["Recorded here", "Common name"], ascending=[False, True])
    OUT.parent.mkdir(exist_ok=True)
    report.to_csv(OUT, index=False)

    # Habitat group (BoCC5's UK breeding habitat; "not assessed" = generalist or non-breeder)
    # and AVONET lifestyle (e.g. Aerial), for every species with either.
    traits = {}
    for r in report.to_dict("records"):
        hab = r["BoCC5 breeding habitat"]
        entry = {}
        if hab and hab.lower() != "nan":
            entry["habitat"] = "No single habitat" if hab == "not assessed" else hab.capitalize()
        if r["AVONET lifestyle"]:
            entry["lifestyle"] = r["AVONET lifestyle"]
        # AVONET trophic niche, in the dashboard's diet categories (terrestrial and aquatic
        # herbivores combined): the app falls back to it for species not in species_diet.json.
        niche = str(r["AVONET trophic niche"] or "")
        if niche and niche.lower() != "nan":
            entry["diet"] = "Herbivore" if niche.startswith("Herbivore") else niche
        if entry:
            traits[r["Latin name"]] = entry
    TRAITS.write_text(json.dumps(dict(sorted(traits.items())), indent=1, sort_keys=True))

    here = report[report["Recorded here"]]
    print(f"Wrote {OUT.relative_to(ROOT)}: {len(report)} species ({len(here)} recorded at the site)\n")
    for label, df in (("Recorded at your site", here), ("All species in your tables", report)):
        st_flag = df["Status check"].str.len().gt(0) & ~df["Status check"].isin(["agrees"])
        print(f"== {label} ({len(df)})")
        print(f"  status: {int((df['Status check'] == 'agrees').sum())} agree, {int(st_flag.sum())} disagree with "
              f"official lists, {int(df['Worth a glance'].ne('').sum())} worth a glance (residency, AVONET)")
        print("  diet:  ", df["Diet check"].str.split(";").str[0].str.split(":").str[0].value_counts().to_dict())
        print(f"  matched: AVONET {int(df['AVONET sheet'].ne('').sum())}, BOU {int(df['BOU category'].ne('').sum())}, "
              f"BoCC5 {int(df['BoCC5'].ne('').sum())}")


if __name__ == "__main__":
    main()
