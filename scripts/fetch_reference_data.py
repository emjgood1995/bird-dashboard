"""Download the reference datasets used by validate_species_tables.py and build_bbs_trends.py
into reference_data/raw/.

These are public research datasets; the folder is git-ignored, so re-run this to rebuild it.
Dryad's own download link sits behind a browser check, so BoCC5 comes from its official
Zenodo mirror (same DOI: 10.5061/dryad.cc2fqz672).
"""
from pathlib import Path

import requests

RAW = Path(__file__).resolve().parent.parent / "reference_data" / "raw"
FILES = {
    # AVONET (Tobias et al. 2022), Supplementary dataset 1, figshare article 16586228
    "avonet_dataset1.xlsx": "https://ndownloader.figshare.com/files/34480856",
    # BOU British List, Excel version updated 3 Feb 2026 (AviList taxonomy)
    "bou_british_list.xlsx": "https://bou.org.uk/wp-content/uploads/2026/02/BOU_British_List_10th-and-58th_AviList_v2025_3Feb.xlsx",
    # Birds of Conservation Concern 5 (Stanbury et al. 2021), SOM Table 1 species results
    "bocc5_species.xlsx": "https://zenodo.org/api/records/5739368/files/SOM_Table_1_UK_BoCC5_species_results.xlsx/content",
    # BTO/JNCC/RSPB Breeding Bird Survey, release "2025 (1994-2024 data)" (Massimino et al. 2025),
    # Zenodo record 18598453: the small files build_bbs_trends.py needs. The full count data
    # (BBS_bird_dataset.csv, 355 MB) is in the same record if wanted.
    "bbs/population_changes.csv": "https://zenodo.org/api/records/18598453/files/population_changes.csv/content",
    "bbs/species_lookup.csv": "https://zenodo.org/api/records/18598453/files/species_lookup.csv/content",
    "bbs/list_of_sensitive_species.csv":
        "https://zenodo.org/api/records/18598453/files/list_of_sensitive_species.csv/content",
}

if __name__ == "__main__":
    RAW.mkdir(parents=True, exist_ok=True)
    for name, url in FILES.items():
        r = requests.get(url, headers={"User-Agent": "bird-dashboard-reference-fetch/1.0"}, timeout=120)
        r.raise_for_status()
        if name.endswith(".xlsx") and not r.content.startswith(b"PK"):  # .xlsx files are zip archives
            raise SystemExit(f"{name}: the download wasn't a spreadsheet; check {url}")
        if name.endswith(".csv") and not r.content.startswith(b'"'):
            raise SystemExit(f"{name}: the download wasn't a CSV file; check {url}")
        (RAW / name).parent.mkdir(parents=True, exist_ok=True)
        (RAW / name).write_bytes(r.content)
        print(f"{name}: {len(r.content) / 1e6:.2f} MB")
