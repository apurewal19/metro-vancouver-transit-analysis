"""Step 4: find busy neighbourhoods without frequent transit.

"Busy" means denser than half of the region's neighbourhoods. Neighbourhoods that touch
are joined into larger areas ("clusters"), then ranked by population.

Reads: data/da_access.geojson, data/stops_with_metrics.geojson
Saves: data/underserved_clusters.csv and .geojson, largest first

Usage:  python src/underserved.py
"""

import geopandas as gpd

from paths import PROCESSED
from settings import BUSY_DENSITY_QUANTILE, LAT_LON_CRS, METRES_CRS

OUTPUT_COLUMNS = [
    "cluster",
    "city",
    "stop_name",
    "population",
    "das",
    "area_km2",
    "density",
    "best_am_peak",
    "best_evening",
    "dist_to_frequent_m",
]


def is_underserved(das):
    """True for busy neighbourhoods without frequent transit. viz.py uses this rule too."""
    has_people = das["pop"] > 0
    busy_density = das.loc[has_people, "density"].quantile(BUSY_DENSITY_QUANTILE)
    return has_people & (das.density >= busy_density) & ~das.weekday_frequent_400m.astype(bool)


def build_clusters(underserved):
    """Join neighbourhoods that touch into clusters, and add up the population of each."""
    # Merge everything into one shape, then split it into its separate pieces.
    clusters = underserved[["geometry"]].dissolve().explode(index_parts=False).reset_index(drop=True)
    clusters["cluster"] = range(len(clusters))

    # Find the cluster each neighbourhood is in. The extra 1 m allows for rounding at the edges.
    tagged = gpd.sjoin(
        underserved,
        clusters[["cluster", "geometry"]].assign(geometry=clusters.buffer(1)),
        predicate="within",
    ).drop(columns="index_right")

    summary = (
        tagged.groupby("cluster")
        .agg(
            population=("pop", "sum"),
            das=("DAUID", "size"),
            city=("city", lambda cities: cities.mode().iloc[0]),  # most common city
            best_am_peak=("best_weekday_am_peak_per_hr_400m", "median"),
            best_evening=("best_weekday_evening_per_hr_400m", "median"),
        )
        .reset_index()
    )
    clusters = clusters.merge(summary, on="cluster")
    clusters["area_km2"] = clusters.area / 1e6
    clusters["density"] = clusters.population / clusters.area_km2
    return clusters


def add_location_details(clusters, stops):
    """Add each cluster's nearest stop and its distance to the nearest frequent stop.

    Distances are in metres, in a straight line from one point inside the cluster.
    """
    centres = gpd.GeoDataFrame(
        clusters[["cluster"]], geometry=clusters.representative_point(), crs=clusters.crs
    )

    nearest_stop = gpd.sjoin_nearest(centres, stops[["stop_name", "geometry"]], how="left")
    nearest_stop = nearest_stop.drop_duplicates("cluster")  # if two stops tie, keep one
    clusters = clusters.merge(nearest_stop[["cluster", "stop_name"]], on="cluster")
    clusters = clusters.sort_values("population", ascending=False)

    frequent_stops = stops[stops.weekday_frequent_allday.astype(bool)]
    centres = centres.set_index("cluster").loc[clusters.cluster]
    clusters["dist_to_frequent_m"] = [frequent_stops.distance(point).min() for point in centres.geometry]
    return clusters


def main():
    das = gpd.read_file(PROCESSED / "da_access.geojson").to_crs(METRES_CRS)
    stops = gpd.read_file(PROCESSED / "stops_with_metrics.geojson").to_crs(METRES_CRS)

    underserved = das[is_underserved(das)]
    clusters = add_location_details(build_clusters(underserved), stops)

    table = clusters[OUTPUT_COLUMNS].round(1)
    table.to_csv(PROCESSED / "underserved_clusters.csv", index=False)
    clusters.to_crs(LAT_LON_CRS).to_file(PROCESSED / "underserved_clusters.geojson", driver="GeoJSON")

    people = underserved["pop"].sum()
    print(f"{people:,.0f} people live in busy neighbourhoods without frequent transit")


if __name__ == "__main__":
    main()
