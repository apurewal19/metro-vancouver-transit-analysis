"""Step 1: count how many trips run each day, each hour and on each route.

Reads: TransLink's schedule
Saves: data/daily_service.csv            trips on each date
       data/trips_by_hour.csv            trips per hour on the typical days
       data/trips_by_route_daytype.csv   trips per route on the typical days

Usage:  python src/stats.py [schedule .zip or folder] [output folder]
"""

import numpy as np
import pandas as pd

from gtfs import (
    MODE_NAMES,
    SAMPLE_DATES,
    active_service_ids,
    feed_and_output_from_args,
    load_trips,
    read_table,
    time_to_seconds,
)

HOURS_COUNTED = 28  # up to 3:59 AM the next day; anything later is added to the last hour

HOLIDAYS = {
    "2026-09-07": "Labour Day",
    "2026-09-30": "Truth and Reconciliation Day",
    "2026-10-12": "Thanksgiving",
    "2026-11-11": "Remembrance Day",
    "2026-12-25": "Christmas Day",
    "2026-12-26": "Boxing Day",
    "2027-01-01": "New Year's Day",
}


def add_start_and_end(trips, feed_folder):
    """Add each trip's first and last departure time, in seconds after midnight."""
    stop_times = read_table(feed_folder, "stop_times", usecols=["trip_id", "departure_time"])
    stop_times["seconds"] = time_to_seconds(stop_times.departure_time)
    trip_times = stop_times.groupby("trip_id").agg(start=("seconds", "min"), end=("seconds", "max"))
    return trips.merge(trip_times, left_on="trip_id", right_index=True, how="left")


def daily_service(trips, calendar, calendar_dates):
    """Count the service running on every date in the schedule."""
    rows = []
    for date in pd.date_range(calendar.start_date.min(), calendar.end_date.max()):
        services = active_service_ids(calendar, calendar_dates, date.strftime("%Y%m%d"))
        running = trips[trips.service_id.isin(services)]
        rows.append(
            {
                "date": date.date(),
                "weekday": date.day_name(),
                "services": len(services),
                "trips": len(running),
                "routes": running.route_id.nunique(),
                # First stop to last stop. Leaves out waiting and driving empty between trips.
                "revenue_hours": round((running.end - running.start).sum() / 3600, 0),
            }
        )
    daily = pd.DataFrame(rows)
    daily["schedule"] = schedule_types(daily)
    daily["holiday"] = daily.date.astype(str).map(HOLIDAYS).fillna("")
    return daily


def schedule_types(daily):
    """Label each date by its schedule, judged by how many trips run.

    Weekdays far below normal are holidays, which use the Sunday schedule. Weekdays
    slightly below normal are the lighter schedule used in late December.
    """
    is_weekday = ~daily.weekday.isin(["Saturday", "Sunday"])
    usual_weekday = daily.loc[is_weekday, "trips"].median()

    labels = daily.weekday.where(~is_weekday, "Weekday")
    labels[is_weekday & (daily.trips < 0.997 * usual_weekday)] = "Reduced weekday"
    labels[is_weekday & (daily.trips < 0.8 * usual_weekday)] = "Holiday (Sunday schedule)"
    return labels


def format_hhmm(seconds):
    """Seconds after midnight to "HH:MM"."""
    return f"{int(seconds) // 3600:02d}:{int(seconds) % 3600 // 60:02d}"


def typical_day_tables(trips, calendar, calendar_dates):
    """Return two tables for the typical days: trips per hour, and trips per route."""
    hourly = []
    route_tables = []
    for day, date in SAMPLE_DATES.items():
        services = active_service_ids(calendar, calendar_dates, date)
        # Trips with no times (the HandyDART placeholder) are dropped.
        running = trips[trips.service_id.isin(services)].dropna(subset=["start"])
        start_hour = (running.start // 3600).clip(0, HOURS_COUNTED - 1).astype(int)
        counts = np.bincount(start_hour, minlength=HOURS_COUNTED)
        hourly.append(
            pd.DataFrame({"daytype": day, "date": date, "hour": range(HOURS_COUNTED), "trips": counts})
        )

        by_route = (
            running.groupby(["route", "route_long_name", "route_type"])
            .agg(trips=("trip_id", "size"), first=("start", "min"), last=("start", "max"))
            .reset_index()
            .rename(columns={"route": "name"})
        )
        by_route["daytype"] = day
        route_tables.append(by_route)
        print(day, date, len(running), "trips:", running.route_type.map(MODE_NAMES).value_counts().to_dict())

    routes = pd.concat(route_tables)
    routes["first"] = routes["first"].map(format_hhmm)
    routes["last"] = routes["last"].map(format_hhmm)
    routes["mode"] = routes.route_type.map(MODE_NAMES)
    return pd.concat(hourly), routes.drop(columns="route_type")


def main():
    feed_folder, output_folder = feed_and_output_from_args()
    calendar = read_table(feed_folder, "calendar")
    calendar_dates = read_table(feed_folder, "calendar_dates")
    trips = add_start_and_end(load_trips(feed_folder), feed_folder)

    daily = daily_service(trips, calendar, calendar_dates)
    daily.to_csv(output_folder / "daily_service.csv", index=False)

    hourly, routes = typical_day_tables(trips, calendar, calendar_dates)
    hourly.to_csv(output_folder / "trips_by_hour.csv", index=False)
    routes.to_csv(output_folder / "trips_by_route_daytype.csv", index=False)


if __name__ == "__main__":
    main()
