"""Shared helpers for reading TransLink's schedule.

The schedule is a zip of tables in a standard format called GTFS. The ones used here:

    routes          one row per route
    trips           one row per trip (a vehicle going one way along a route)
    stop_times      the time of each stop on each trip
    stops           stop names and locations
    calendar        which days of the week each service runs
    calendar_dates  exceptions, such as holidays

Each trip belongs to a "service". To find the trips on a date, find the services
running that day, then the trips that belong to them.
"""

import sys
import zipfile
from pathlib import Path

import pandas as pd

from paths import GTFS_ZIP, PROCESSED

DAY_COLUMNS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]

# Codes used in the routes table.
MODE_NAMES = {
    "3": "Bus",
    "1": "SkyTrain",
    "2": "West Coast Express",
    "4": "SeaBus",
    "715": "HandyDART",
}

# The typical days used throughout: a normal week with no holidays.
SAMPLE_DATES = {"weekday": "20261118", "saturday": "20261121", "sunday": "20261122"}

# Codes used in the calendar_dates table.
SERVICE_ADDED = "1"
SERVICE_REMOVED = "2"


def feed_and_output_from_args() -> tuple[Path, Path]:
    """Return the schedule to read and the folder to save to, if given on the command line.

    By default, reads the saved fall 2026 schedule and saves to data/.
    """
    feed_folder = Path(sys.argv[1]) if len(sys.argv) > 1 else GTFS_ZIP
    output_folder = Path(sys.argv[2]) if len(sys.argv) > 2 else PROCESSED
    return feed_folder, output_folder


def read_table(feed_folder: Path, name: str, **kwargs) -> pd.DataFrame:
    """Read one table (e.g. "trips") from the zip or an unzipped folder, as text."""
    if Path(feed_folder).suffix == ".zip":
        with zipfile.ZipFile(feed_folder) as feed, feed.open(f"{name}.txt") as table:
            return pd.read_csv(table, dtype=str, **kwargs)
    return pd.read_csv(Path(feed_folder) / f"{name}.txt", dtype=str, **kwargs)


def time_to_seconds(times: pd.Series) -> pd.Series:
    """Convert "HH:MM:SS" to seconds after midnight. 25:00:00 means 1 AM the next day."""
    parts = times.str.strip().str.split(":", expand=True).astype(int)
    return parts[0] * 3600 + parts[1] * 60 + parts[2]


def active_service_ids(calendar: pd.DataFrame, calendar_dates: pd.DataFrame, date: str) -> set:
    """Return the services running on `date` ("YYYYMMDD"), allowing for holidays."""
    weekday_column = DAY_COLUMNS[pd.Timestamp(date).weekday()]
    in_weekly_pattern = (
        (calendar[weekday_column] == "1") & (calendar.start_date <= date) & (calendar.end_date >= date)
    )
    services = set(calendar.loc[in_weekly_pattern, "service_id"])

    exceptions = calendar_dates[calendar_dates.date == date]
    services |= set(exceptions.loc[exceptions.exception_type == SERVICE_ADDED, "service_id"])
    services -= set(exceptions.loc[exceptions.exception_type == SERVICE_REMOVED, "service_id"])
    return services


def load_trips(feed_folder: Path) -> pd.DataFrame:
    """Return every trip with its route details.

    The `route` column is the public name, e.g. "33" (stored as "033") or "Expo Line".
    """
    routes = read_table(feed_folder, "routes")
    trips = read_table(feed_folder, "trips").merge(
        routes[["route_id", "route_short_name", "route_long_name", "route_type"]], on="route_id"
    )
    trips["route"] = trips.route_short_name.fillna(trips.route_long_name).str.lstrip("0")
    return trips
