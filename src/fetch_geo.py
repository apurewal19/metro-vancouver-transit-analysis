"""Step 0: download the 2021 Census map boundaries for Metro Vancouver. Run once.

The population table has to be downloaded by hand. Save
https://www150.statcan.gc.ca/n1/tbl/csv/98100015-eng.zip as data/raw/t98100015.zip.

Saves: data/raw/csd_5915.geojson   cities
       data/raw/da_5915.geojson    neighbourhoods (census "dissemination areas")

Usage:  python src/fetch_geo.py
"""

import json
import sys
import urllib.parse
import urllib.request

from paths import CSD_GEOJSON, DA_GEOJSON

SERVICE_URL = (
    "https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/{layer}/query"
)
CSD_LAYER = 9  # cities
DA_LAYER = 12  # neighbourhoods
PAGE_SIZE = 1000  # the most the server returns at once


def fetch_layer(layer, where, fields, output_path):
    """Download every shape matching `where`, one page at a time, and save as a map file."""
    features = []
    offset = 0
    while True:
        query = urllib.parse.urlencode(
            {
                "where": where,
                "outFields": fields,
                "outSR": 4326,  # latitude/longitude
                "f": "geojson",
                "resultOffset": offset,
                "resultRecordCount": PAGE_SIZE,
                "orderByFields": "OBJECTID",
            }
        )
        url = SERVICE_URL.format(layer=layer) + "?" + query
        with urllib.request.urlopen(url, timeout=120) as response:
            page = json.load(response)
        features += page["features"]
        print(f"layer {layer}: {len(features)} features", file=sys.stderr)
        if len(page["features"]) < PAGE_SIZE:
            break
        offset += PAGE_SIZE

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": features}, f)


def main():
    # 5915 is the census code for Metro Vancouver.
    fetch_layer(CSD_LAYER, "CSDUID LIKE '5915%'", "CSDUID,CSDNAME,CSDTYPE,LANDAREA", CSD_GEOJSON)
    fetch_layer(DA_LAYER, "DAUID LIKE '5915%'", "DAUID,LANDAREA", DA_GEOJSON)


if __name__ == "__main__":
    main()
