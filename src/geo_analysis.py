"""Step 3: find out who lives near a frequent stop, by neighbourhood and by city.

Names used in the code and data:
    DA   "dissemination area", a census area of a few hundred people. The README calls
         these neighbourhoods.
    CSD  "census subdivision", a city or town.

Each neighbourhood is treated as one point. It has frequent transit if a frequent stop
is within walking distance of that point, in a straight line.

Reads: data/stop_metrics.csv and the census files in data/raw/
Saves: data/stop_metrics.csv             same stops, with their city and DA added
       data/stops_with_metrics.geojson   the same, as a map
       data/da_access.csv and .geojson   one row per neighbourhood
       data/city_summary.csv             one row per city

Usage:  python src/geo_analysis.py
"""

import geopandas as gpd
import numpy as np
import pandas as pd

from paths import CSD_GEOJSON, DA_GEOJSON, PROCESSED, population_csv
from settings import FREQUENT_PER_HOUR, LAT_LON_CRS, METRES_CRS, WALK_DISTANCE_M

POPULATION_COLUMN = "Population and dwelling counts (5): Population, 2021 [1]"

# Columns this script adds to stop_metrics.csv. Removed first, so it can be run again.
ADDED_STOP_COLUMNS = ["CSDNAME", "CSDTYPE", "DAUID", "city"]


def city_name(row):
    """Return a readable city name.

    Langley and North Vancouver are each two places with the same name, so the type is
    added to tell them apart ("CY" means city).
    """
    if pd.isna(row.CSDNAME):
        return "Outside Metro Vancouver"
    if row.CSDTYPE == "IRI":  # grouped, because each is too small to compare
        return "First Nations reserves"
    if row.CSDNAME == "Metro Vancouver A":
        return "Electoral Area A (UBC area)"
    if row.CSDNAME == "Langley":
        return "Langley (City)" if row.CSDTYPE == "CY" else "Langley (Township)"
    if row.CSDNAME == "North Vancouver":
        return "North Vancouver (City)" if row.CSDTYPE == "CY" else "North Vancouver (District)"
    return row.CSDNAME


def load_population():
    """Return the 2021 population of each neighbourhood."""
    population = pd.read_csv(population_csv(), dtype=str, encoding="utf-8-sig")
    population = population[["DGUID", POPULATION_COLUMN]].rename(columns={POPULATION_COLUMN: "pop"})
    population["DAUID"] = population.DGUID.str[-8:]  # the last 8 digits are the DA number
    population["pop"] = pd.to_numeric(population["pop"], errors="coerce").fillna(0)
    return population[["DAUID", "pop"]]


def load_census_areas():
    """Return the city shapes, and the neighbourhood shapes with population and density."""
    municipalities = gpd.read_file(CSD_GEOJSON).to_crs(METRES_CRS)
    municipalities["city"] = municipalities.apply(city_name, axis=1)

    das = gpd.read_file(DA_GEOJSON).to_crs(METRES_CRS)
    das = das.merge(load_population(), on="DAUID", how="left")
    das["pop"] = das["pop"].fillna(0)
    das["density"] = das["pop"] / das.LANDAREA.astype(float)  # people per km²
    return municipalities, das


def da_points(das, municipalities):
    """Return one point inside each neighbourhood, with the city it falls in."""
    points = das[["DAUID", "geometry"]].copy()
    points["geometry"] = das.representative_point()
    points = gpd.sjoin(points, municipalities[["city", "geometry"]], how="left", predicate="within")
    return points.drop(columns="index_right")


def load_stops(municipalities, das):
    """Return the stops as map points, with the city and neighbourhood each is in."""
    stops = pd.read_csv(PROCESSED / "stop_metrics.csv", dtype={"stop_id": str, "stop_code": str})
    stops = stops.drop(columns=ADDED_STOP_COLUMNS, errors="ignore")
    stops = gpd.GeoDataFrame(
        stops,
        geometry=gpd.points_from_xy(stops.stop_lon, stops.stop_lat),
        crs=LAT_LON_CRS,
    ).to_crs(METRES_CRS)
    stops = gpd.sjoin(
        stops, municipalities[["CSDNAME", "CSDTYPE", "geometry"]], how="left", predicate="within"
    )
    stops = stops.drop(columns="index_right")
    stops = gpd.sjoin(stops, das[["DAUID", "geometry"]], how="left", predicate="within")
    stops = stops.drop(columns="index_right")
    stops["city"] = stops.apply(city_name, axis=1)
    return stops


def add_access_columns(das, points, stops):
    """Add the best service within walking distance of each neighbourhood."""
    walk_areas = points.assign(geometry=points.buffer(WALK_DISTANCE_M))

    def nearby(stop_subset, column, how):
        """Combine `column` across the stops within walking distance of each neighbourhood."""
        joined = gpd.sjoin(walk_areas, stop_subset[[column, "geometry"]], predicate="intersects")
        return das.DAUID.map(joined.groupby("DAUID")[column].agg(how)).fillna(0)

    for day in ["weekday", "saturday", "sunday"]:
        frequent_stops = stops[stops[f"{day}_frequent_allday"]]
        das[f"{day}_frequent_400m"] = nearby(frequent_stops, f"{day}_departures", "size") > 0

    for column in [
        "weekday_am_peak_per_hr",
        "weekday_evening_per_hr",
        "weekday_late_per_hr",
        "weekday_last",
        "sunday_evening_per_hr",
    ]:
        das[f"best_{column}_400m"] = nearby(stops, column, "max")

    das["any_stop_400m"] = nearby(stops, "weekday_departures", "size") > 0


def city_summary(stops, das):
    """Return one row per city: the share of its residents and stops with frequent service."""

    def pct_stops(is_match):
        return round(100 * is_match.mean(), 1)

    def pct_residents(city_das, has_access):
        total = city_das["pop"].sum()
        return round(100 * city_das.loc[has_access, "pop"].sum() / total, 1) if total else np.nan

    rows = []
    for city, city_stops in stops.groupby("city"):
        city_das = das[das.city == city]
        morning = city_stops.weekday_am_peak_per_hr
        evening = city_stops.weekday_evening_per_hr
        rows.append(
            {
                "city": city,
                "population_2021": int(city_das["pop"].sum()),
                "stops": len(city_stops),
                "pct_stops_frequent_allday_weekday": pct_stops(city_stops.weekday_frequent_allday),
                "pct_stops_frequent_allday_sunday": pct_stops(city_stops.sunday_frequent_allday),
                "pct_residents_within_400m_frequent_weekday": pct_residents(
                    city_das, city_das.weekday_frequent_400m
                ),
                "pct_residents_within_400m_frequent_sunday": pct_residents(
                    city_das, city_das.sunday_frequent_400m
                ),
                "pct_peak_frequent_stops_still_frequent_evening": pct_stops(
                    evening[morning >= FREQUENT_PER_HOUR] >= FREQUENT_PER_HOUR
                ),
                "median_ratio_evening_to_peak": round((evening / morning.replace(0, np.nan)).median(), 2),
                "pct_stops_last_departure_before_10pm": pct_stops(city_stops.weekday_last < 22),
                "pct_stops_no_sunday_service": pct_stops(city_stops.sunday_departures == 0),
            }
        )
    return pd.DataFrame(rows).sort_values("population_2021", ascending=False)


def main():
    municipalities, das = load_census_areas()
    points = da_points(das, municipalities)
    das["city"] = points.city.values

    stops = load_stops(municipalities, das)
    stops.to_crs(LAT_LON_CRS).to_file(PROCESSED / "stops_with_metrics.geojson", driver="GeoJSON")
    stops.drop(columns="geometry").to_csv(PROCESSED / "stop_metrics.csv", index=False)

    add_access_columns(das, points, stops)
    das.to_crs(LAT_LON_CRS).to_file(PROCESSED / "da_access.geojson", driver="GeoJSON")
    das.drop(columns="geometry").to_csv(PROCESSED / "da_access.csv", index=False)

    cities = city_summary(stops, das)
    cities.to_csv(PROCESSED / "city_summary.csv", index=False)

    share = das.loc[das.weekday_frequent_400m, "pop"].sum() / das["pop"].sum()
    print(f"{share:.1%} of residents have frequent transit nearby on weekdays")


if __name__ == "__main__":
    main()
