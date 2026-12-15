"""Step 2: count departures at every stop and mark the frequent ones.

All routes at a stop are counted together.

Reads: TransLink's schedule
Saves: data/stop_metrics.csv             one row per stop
       data/stop_hourly_departures.csv   departures in each hour at each stop

Columns in stop_metrics.csv, each starting with weekday_, saturday_ or sunday_:
    departures        departures that day
    first, last       first and last departure, in hours after midnight (22.5 = 10:30 PM)
    frequent_allday   True if the stop is frequent (see settings.py)
    ..._per_hr        average departures per hour at that time of day

Usage:  python src/stop_metrics.py [schedule .zip or folder] [output folder]
"""

import pandas as pd

from gtfs import (
    SAMPLE_DATES,
    active_service_ids,
    feed_and_output_from_args,
    load_trips,
    read_table,
    time_to_seconds,
)
from settings import FREQUENT_PER_HOUR, FREQUENT_WINDOW_END, FREQUENT_WINDOW_START

# The hours averaged for each time of day. 7 means 7:00 to 7:59.
TIME_WINDOWS = {
    "am_peak": [7, 8],
    "midday": [10, 11, 12, 13, 14],
    "evening": [19, 20, 21],
    "late": [22, 23],
}

HOURS_COUNTED = range(30)  # up to 5:59 AM the next day

STOP_COLUMNS = [
    "stop_id",
    "stop_code",
    "stop_name",
    "stop_lat",
    "stop_lon",
    "wheelchair_boarding",
    "parent_station",
]


def load_departures(feed_folder):
    """Return every departure a rider can board.

    Leaves out the last stop of each trip and any stop marked as drop-off only.
    """
    stop_times = read_table(
        feed_folder,
        "stop_times",
        usecols=["trip_id", "departure_time", "stop_id", "stop_sequence", "pickup_type"],
    )
    stop_times["seconds"] = time_to_seconds(stop_times.departure_time)
    stop_times["seq"] = stop_times.stop_sequence.astype(int)

    last_seq_of_trip = stop_times.groupby("trip_id").seq.transform("max")
    is_final_stop = stop_times.seq >= last_seq_of_trip
    is_drop_off_only = stop_times.pickup_type.fillna("0") == "1"
    return stop_times[~is_final_stop & ~is_drop_off_only]


def day_metrics(stops, departures, trips, calendar, calendar_dates, day, date):
    """Add one day's columns to `stops`, and return its departures per stop per hour."""
    running = trips[trips.service_id.isin(active_service_ids(calendar, calendar_dates, date))]
    day_departures = departures.merge(running[["trip_id", "route", "route_type"]], on="trip_id")
    by_stop = day_departures.groupby("stop_id")

    # One row per stop, one column per hour.
    per_hour = (
        day_departures.assign(hour=day_departures.seconds // 3600)
        .groupby(["stop_id", "hour"])
        .size()
        .unstack(fill_value=0)
        .reindex(columns=HOURS_COUNTED, fill_value=0)
    )

    stops[f"{day}_departures"] = by_stop.size()
    stops[f"{day}_first"] = by_stop.seconds.min() / 3600
    stops[f"{day}_last"] = by_stop.seconds.max() / 3600

    frequent_hours = list(range(FREQUENT_WINDOW_START[day], FREQUENT_WINDOW_END))
    stops[f"{day}_frequent_allday"] = (per_hour[frequent_hours] >= FREQUENT_PER_HOUR).all(axis=1)

    for window, hours in TIME_WINDOWS.items():
        stops[f"{day}_{window}_per_hr"] = per_hour[hours].sum(axis=1) / len(hours)

    if day == "weekday":
        stops["routes"] = by_stop.route.apply(lambda names: " ".join(sorted(set(names))))
        stops["modes"] = by_stop.route_type.apply(lambda codes: " ".join(sorted(set(codes))))
    return per_hour


def main():
    feed_folder, output_folder = feed_and_output_from_args()
    calendar = read_table(feed_folder, "calendar")
    calendar_dates = read_table(feed_folder, "calendar_dates")
    trips = load_trips(feed_folder)
    departures = load_departures(feed_folder)

    # Keep stops and platforms (type 0 or blank), not station buildings or entrances.
    all_stops = read_table(feed_folder, "stops")
    is_stop = all_stops.location_type.fillna("0") == "0"
    stops = all_stops.loc[is_stop, STOP_COLUMNS].copy().set_index("stop_id")

    hourly = {}
    for day, date in SAMPLE_DATES.items():
        hourly[day] = day_metrics(stops, departures, trips, calendar, calendar_dates, day, date)

    # Stops with no service that day: 0 departures, not frequent.
    for column in stops.columns:
        if column.endswith(("departures", "per_hr")):
            stops[column] = stops[column].fillna(0)
        if column.endswith("frequent_allday"):
            stops[column] = stops[column].eq(True)

    stops = stops[stops.weekday_departures > 0]
    stops.to_csv(output_folder / "stop_metrics.csv")

    hourly = pd.concat(hourly, names=["daytype", "stop_id"])
    hourly = hourly[hourly.index.get_level_values("stop_id").isin(stops.index)]
    hourly.columns = [f"hour_{hour:02d}" for hour in hourly.columns]
    hourly.to_csv(output_folder / "stop_hourly_departures.csv")
    print(f"{len(stops):,} stops, {stops.weekday_frequent_allday.mean():.0%} of them frequent on weekdays")


if __name__ == "__main__":
    main()
