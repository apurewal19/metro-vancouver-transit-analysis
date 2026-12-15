"""Where the project's files are kept."""

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data"
FIGURES = ROOT / "figures"

GTFS_ZIP = RAW / "google_transit_2026-12-11.zip"
CSD_GEOJSON = RAW / "csd_5915.geojson"
DA_GEOJSON = RAW / "da_5915.geojson"
POP_ZIP = RAW / "t98100015.zip"

for p in (RAW, FIGURES):
    p.mkdir(parents=True, exist_ok=True)


def population_csv() -> Path:
    """Return the census population file, unzipping it the first time."""
    csv = RAW / "98100015.csv"
    if not csv.exists():
        with zipfile.ZipFile(POP_ZIP) as z:
            z.extract("98100015.csv", RAW)
    return csv
