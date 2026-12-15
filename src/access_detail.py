"""Step 5: look at frequent transit by hour and by density, and test other definitions.

Distances here are measured exactly. Step 3 uses a close approximation, so results can
differ by a few tenths of a percent.

Reads: data/stop_hourly_departures.csv, data/stops_with_metrics.geojson,
       data/da_access.csv and the census files in data/raw/
Saves: data/hourly_access.csv       share of residents with frequent service, hour by hour
       data/access_by_density.csv   Vancouver and Surrey at the same density
       data/sensitivity.csv         results with other walking distances and frequencies

Usage:  python src/access_detail.py
"""

import geopandas as gpd
import numpy as np
import pandas as pd

from geo_analysis import da_points, load_census_areas
from paths import PROCESSED
from settings import (
    FREQUENT_PER_HOUR,
    FREQUENT_WINDOW_END,
    FREQUENT_WINDOW_START,
    METRES_CRS,
    WALK_DISTANCE_M,
)

# The other definitions to test.
TEST_DISTANCES_M = [200, 300, 400, 600, 800]
TEST_PER_HOUR = {2: "Every 30 min", 3: "Every 20 min", 4: "Every 15 min", 6: "Every 10 min"}
COMPARE_CITIES = ["Vancouver", "Surrey"]

# Density groups, in people per km².
DENSITY_BANDS = [0, 2500, 4000, 6000, 8000, 12000, np.inf]
DENSITY_LABELS = ["Under 2,500", "2,500–4,000", "4,000–6,000", "6,000–8,000", "8,000–12,000", "12,000+"]


def stop_pairs(points, stops, max_distance):
    """Return every neighbourhood and stop within `max_distance` metres of each other."""
    areas = points[["DAUID", "geometry"]].assign(geometry=points.buffer(max_distance + 1))
    pairs = gpd.sjoin(areas, stops[["stop_id", "geometry"]], predicate="intersects")
    da_xy = points.set_index("DAUID").geometry
    stop_xy = stops.set_index("stop_id").geometry
    pairs["walk_m"] = da_xy.loc[pairs.DAUID].distance(stop_xy.loc[pairs.stop_id], align=False).values
    return pairs[pairs.walk_m <= max_distance][["DAUID", "stop_id", "walk_m"]]


def share_of_residents(population, served_das, das_subset=None):
    """Return the percent of residents who live in `served_das`, for everyone or just `das_subset`."""
    pop = population if das_subset is None else population[population.index.isin(das_subset)]
    return 100 * pop[pop.index.isin(served_das)].sum() / pop.sum()


def hourly_access(pairs, hourly, population):
    """Return the share of residents near a stop with frequent service, for each hour and day."""
    nearby = pairs[pairs.walk_m <= WALK_DISTANCE_M]
    rows = []
    for day, day_hours in hourly.groupby("daytype"):
        day_hours = day_hours.set_index("stop_id")
        for column in [c for c in day_hours.columns if c.startswith("hour_")]:
            frequent_stops = day_hours.index[day_hours[column] >= FREQUENT_PER_HOUR]
            served = nearby.loc[nearby.stop_id.isin(frequent_stops), "DAUID"].unique()
            rows.append(
                {
                    "daytype": day,
                    "hour": int(column[5:]),
                    "pct_residents_frequent": round(share_of_residents(population, served), 1),
                }
            )
    return pd.DataFrame(rows)


def sensitivity(pairs, hourly, population, das):
    """Return the share of residents with frequent transit under each definition tested."""
    weekday = hourly[hourly.daytype == "weekday"].set_index("stop_id")
    window = [f"hour_{h:02d}" for h in range(FREQUENT_WINDOW_START["weekday"], FREQUENT_WINDOW_END)]
    areas = {"Region": None, **{city: das.loc[das.city == city, "DAUID"] for city in COMPARE_CITIES}}

    rows = []
    for per_hour, label in TEST_PER_HOUR.items():
        frequent_stops = weekday.index[(weekday[window] >= per_hour).all(axis=1)]
        for distance in TEST_DISTANCES_M:
            near = pairs[(pairs.walk_m <= distance) & pairs.stop_id.isin(frequent_stops)]
            served = near.DAUID.unique()
            for area, subset in areas.items():
                rows.append(
                    {
                        "per_hour": per_hour,
                        "frequency": label,
                        "distance_m": distance,
                        "area": area,
                        "pct_residents": round(share_of_residents(population, served, subset), 1),
                    }
                )
    return pd.DataFrame(rows)


def access_by_density():
    """Return the share of residents with frequent transit, by density and area."""
    das = pd.read_csv(PROCESSED / "da_access.csv")
    das = das[das["pop"] > 0].copy()
    das["density_band"] = pd.cut(das.density, DENSITY_BANDS, labels=DENSITY_LABELS)
    das["area"] = das.city.where(das.city.isin(COMPARE_CITIES), "Rest of region")
    das["pop_frequent"] = das["pop"] * das.weekday_frequent_400m

    table = (
        das.groupby(["density_band", "area"], observed=True)
        .agg(residents=("pop", "sum"), residents_frequent=("pop_frequent", "sum"))
        .reset_index()
    )
    table["pct_residents_frequent"] = (100 * table.residents_frequent / table.residents).round(1)
    return table


def main():
    municipalities, das = load_census_areas()
    points = da_points(das, municipalities)
    das["city"] = points.city.values
    population = das.set_index("DAUID")["pop"]

    stops = gpd.read_file(PROCESSED / "stops_with_metrics.geojson").to_crs(METRES_CRS)
    hourly = pd.read_csv(PROCESSED / "stop_hourly_departures.csv", dtype={"stop_id": str})
    pairs = stop_pairs(points, stops, max(TEST_DISTANCES_M))

    hourly_access(pairs, hourly, population).to_csv(PROCESSED / "hourly_access.csv", index=False)
    access_by_density().to_csv(PROCESSED / "access_by_density.csv", index=False)
    sensitivity(pairs, hourly, population, das).to_csv(PROCESSED / "sensitivity.csv", index=False)


if __name__ == "__main__":
    main()
