"""Step 6: draw the charts and maps.

Main charts:
    01  share of residents with frequent transit, by city
    02  number of people without it, by city
    03  Vancouver and Surrey compared at the same density
    04  map of busy neighbourhoods without it

Extra charts:
    a1  which schedule runs on each date
    a2  trips per hour
    a3  share of people with a frequent bus or train nearby, hour by hour
    a4  stops with frequent service, morning rush and evening
    a5  map of when the last bus leaves each stop
    a6  the ten largest busy areas without frequent transit
    a7  Vancouver and Surrey under other definitions of frequent transit

Reads: the tables and map files in data/
Saves: figures/*.png and data/peak_vs_evening_by_city.csv

Usage:  python src/viz.py
"""

import geopandas as gpd
import matplotlib.patheffects as path_effects
import numpy as np
import pandas as pd
from matplotlib.patches import Patch, Rectangle
from matplotlib.ticker import FuncFormatter, PercentFormatter

from paths import CSD_GEOJSON, FIGURES, PROCESSED
from plot_style import (
    BLUE,
    GREEN,
    GREY,
    GRID,
    LIGHT_BLUE,
    LIGHT_GREY,
    LIGHT_ORANGE,
    ORANGE,
    SOURCE_BOTH,
    SOURCE_GTFS,
    SUBTITLE,
    TEXT,
    apply_style,
    finish,
    plt,
)
from settings import FREQUENT_PER_HOUR, METRES_CRS, MIN_CITY_POPULATION, WALK_DISTANCE_M
from underserved import is_underserved

# Edges of the region map, in metres.
MAP_X = (480000, 545000)
MAP_Y = (5428000, 5476000)

# Names for the five largest areas without frequent transit, largest first. Picked by hand
# from nearby streets, so check them if the data changes.
CLUSTER_NAMES = ["Clayton", "East Newton", "North Delta", "West Newton", "Newton"]
# How far to move each name from its area on the map, so they don't overlap.
CLUSTER_LABEL_OFFSETS = [(0, 70), (40, -85), (-55, 75), (-70, -80), (35, 85)]

DAY_COLOURS = {"weekday": BLUE, "saturday": LIGHT_ORANGE, "sunday": GREEN}
DAY_LABELS = {"weekday": "Weekday", "saturday": "Saturday", "sunday": "Sunday"}

# White outline that keeps text readable on top of lines and maps.
HALO = [path_effects.withStroke(linewidth=3, foreground="white")]

thousands = FuncFormatter(lambda value, _: f"{value:,.0f}")


def hour_label(hour):
    """17 -> '5 PM'. Hours past 24 are the next morning, so 25 -> '1 AM'."""
    hour = int(hour) % 24
    suffix = "AM" if hour < 12 else "PM"
    return f"{hour % 12 or 12} {suffix}"


def short_stop_name(name):
    """'Southbound 194 St @ 68 Ave' -> '194 St & 68 Ave'."""
    return name.split(" ", 1)[1].replace(" @ ", " & ") if " @ " in name else name


def light_axes(ax, grid_axis="y"):
    """Add light grid lines behind the chart."""
    ax.grid(axis=grid_axis, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


def fig_service_calendar():
    """a1: a calendar of which schedule runs each day, and typical trips per day."""
    daily = pd.read_csv(PROCESSED / "daily_service.csv", parse_dates=["date"], keep_default_na=False)
    first_monday = daily.date.min() - pd.Timedelta(days=daily.date.min().day_of_week)
    daily["week"] = (daily.date - first_monday).dt.days // 7
    daily["row"] = daily.date.dt.day_of_week

    schedule_colours = {
        "Weekday": BLUE,
        "Reduced weekday": LIGHT_BLUE,
        "Saturday": LIGHT_ORANGE,
        "Sunday": GREEN,
        "Holiday (Sunday schedule)": GREEN,
    }

    fig = plt.figure(figsize=(14, 6))
    grid = fig.add_gridspec(1, 2, width_ratios=[2.7, 1], wspace=0.22)
    cal = fig.add_subplot(grid[0])
    bars = fig.add_subplot(grid[1])

    # Calendar: one square per day, one column per week.
    for day in daily.itertuples():
        cal.add_patch(
            Rectangle(
                (day.week, 6 - day.row),
                0.92,
                0.92,
                facecolor=schedule_colours[day.schedule],
                edgecolor=TEXT if day.holiday else "none",
                linewidth=1.6,
            )
        )
        cal.text(
            day.week + 0.46,
            6 - day.row + 0.46,
            str(day.date.day),
            ha="center",
            va="center",
            fontsize=7.5,
            color=TEXT if day.schedule in ("Saturday", "Reduced weekday") else "white",
            fontweight="bold" if day.holiday else "normal",
        )
    weeks = daily.week.max() + 1
    cal.set_xlim(-0.1, weeks)
    cal.set_ylim(-2.7, 7.7)
    cal.set_yticks([6 - i + 0.46 for i in range(7)])
    cal.set_yticklabels(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])
    cal.set_xticks([])
    for spine in cal.spines.values():
        spine.set_visible(False)
    cal.tick_params(length=0)

    # Month names, above the week with the 1st of the month.
    for month_start in daily[daily.date.dt.day == 1].itertuples():
        cal.text(month_start.week + 0.05, 7.15, f"{month_start.date:%B %Y}", fontsize=9, color=SUBTITLE)
    first = daily.date.iloc[0]
    cal.text(0.05, 7.15, f"{first:%B %Y}", fontsize=9, color=SUBTITLE)

    holidays = daily[daily.holiday != ""]
    holiday_items = [f"{d.date.day} {d.date:%b} {d.holiday}" for d in holidays.itertuples()]
    half = (len(holiday_items) + 1) // 2
    holiday_text = "  ·  ".join(holiday_items[:half]) + "\n" + "  ·  ".join(holiday_items[half:])
    cal.text(
        0, -0.25, "Outlined: statutory holidays.\n", fontsize=8.5, color=TEXT, va="top", fontweight="bold"
    )
    cal.text(0, -0.62, holiday_text, fontsize=8.5, color=SUBTITLE, va="top", linespacing=1.5)

    legend = [
        Patch(color=BLUE, label="Weekday"),
        Patch(color=LIGHT_BLUE, label="Weekday, slightly reduced"),
        Patch(color=LIGHT_ORANGE, label="Saturday"),
        Patch(color=GREEN, label="Sunday schedule"),
    ]
    cal.legend(handles=legend, loc="lower left", bbox_to_anchor=(0, 0), ncol=4, fontsize=9, handlelength=1.2)

    # Bars: typical trips per day.
    typical = (
        daily[daily.schedule.isin(["Weekday", "Saturday", "Sunday"])].groupby("schedule").trips.median()
    ).reindex(["Weekday", "Saturday", "Sunday"])
    y = np.arange(len(typical))[::-1]
    bars.barh(y, typical.values, color=[BLUE, LIGHT_ORANGE, GREEN], height=0.6)
    weekday_trips = typical["Weekday"]
    for yi, (label, trips) in zip(y, typical.items()):
        change = (
            "" if label == "Weekday" else f"  ({(trips / weekday_trips - 1) * 100:.0f}%)".replace("-", "−")
        )
        bars.text(trips + 400, yi, f"{trips:,.0f}{change}", va="center", fontsize=9.5, color=TEXT)
    bars.set_yticks(y)
    bars.set_yticklabels(["Weekday", "Saturday", "Sunday /\nholiday"])
    bars.set_xlim(0, weekday_trips * 1.45)
    bars.xaxis.set_major_formatter(thousands)
    bars.set_xticks([0, 10000, 20000])
    bars.set_title("Typical trips per day", loc="left", fontsize=10.5, color=TEXT, pad=12)
    light_axes(bars, "x")

    finish(
        fig,
        "a1_service_calendar.png",
        "A third fewer buses and trains run on Sundays and most holidays",
        f"The schedule used each day (bus, SkyTrain, SeaBus and West Coast Express), {first.day} {first:%b %Y} to "
        f"{daily.date.iloc[-1].day} {daily.date.iloc[-1]:%b %Y}",
        source=SOURCE_GTFS,
    )


def fig_trips_by_hour():
    """a2: trips starting in each hour."""
    hourly = pd.read_csv(PROCESSED / "trips_by_hour.csv")
    hourly = hourly[(hourly.hour >= 4) & (hourly.hour <= 27)]

    fig, ax = plt.subplots(figsize=(11, 5))
    for day, rows in hourly.groupby("daytype", sort=False):
        ax.plot(rows.hour, rows.trips, color=DAY_COLOURS[day], lw=2.4, label=DAY_LABELS[day])

    weekday = hourly[hourly.daytype == "weekday"].set_index("hour").trips
    for hours, label in [(range(4, 12), "Morning rush"), (range(12, 20), "Afternoon rush")]:
        peak_hour = weekday.loc[list(hours)].idxmax()
        ax.annotate(
            f"{label}\n{weekday[peak_hour]:,} trips, {hour_label(peak_hour)} hour",
            (peak_hour, weekday[peak_hour]),
            xytext=(0, 12),
            textcoords="offset points",
            ha="center",
            fontsize=9,
            color=BLUE,
            path_effects=HALO,
        )

    ticks = range(4, 28, 2)
    ax.set_xticks(ticks)
    ax.set_xticklabels([hour_label(h) for h in ticks])
    ax.set_xlim(4, 27)
    ax.set_ylim(0, weekday.max() * 1.18)
    ax.yaxis.set_major_formatter(thousands)
    ax.set_ylabel("Trips starting in the hour")
    ax.set_xlabel("Hour of day")
    light_axes(ax)
    ax.legend(loc="upper right", fontsize=10)
    finish(
        fig,
        "a2_trips_by_hour.png",
        "Weekdays have two rush hours; weekend service stays steady through the day",
        "Bus and train trips starting in each hour on a typical weekday, Saturday and Sunday (18, 21 and 22 Nov 2026)",
        source=SOURCE_GTFS,
    )


def region_share_near_frequent():
    """Return the percent of all residents with frequent transit."""
    das = pd.read_csv(PROCESSED / "da_access.csv")
    return 100 * das.loc[das.weekday_frequent_400m, "pop"].sum() / das["pop"].sum()


def fig_access_by_city(cities):
    """01: share of residents with frequent transit, by city."""
    cities = cities.sort_values("pct_residents_within_400m_frequent_weekday")
    values = cities.pct_residents_within_400m_frequent_weekday
    labels = [f"{city}  ({pop / 1000:,.0f}k)" for city, pop in zip(cities.city, cities.population_2021)]
    region = region_share_near_frequent()

    fig, ax = plt.subplots(figsize=(11, 7.2))
    colours = [BLUE if value >= region else LIGHT_BLUE for value in values]
    ax.barh(labels, values, color=colours, height=0.7)
    for y, value in enumerate(values):
        ax.text(
            value + 1,
            y,
            f"{value:.0f}%",
            va="center",
            fontsize=9.5,
            color=TEXT,
            fontweight="bold",
            path_effects=HALO,
        )

    ax.axvline(region, color=ORANGE, lw=1.3, ls="--", zorder=0)
    ax.text(
        region + 0.8,
        len(cities) - 0.35,
        f"Metro Vancouver overall: {region:.0f}%",
        color=ORANGE,
        fontsize=9.5,
        va="bottom",
    )
    ax.set_xlim(0, 100)
    ax.set_ylim(-0.6, len(cities) - 0.1)
    ax.xaxis.set_major_formatter(PercentFormatter(decimals=0))
    ax.set_xlabel("Residents with frequent transit nearby")
    light_axes(ax, "x")
    finish(
        fig,
        "01_frequent_transit_by_city.png",
        f"About half of Metro Vancouver ({region:.0f}%) has frequent transit, but it depends on the city",
        "Share of residents with a bus or train at least every 15 minutes, 6 AM to 9 PM on weekdays, "
        "within a 5-minute walk.\nCities with 15,000+ residents; population in brackets.",
    )


def fig_people_without(cities):
    """02: number of people without frequent transit, by city."""
    cities = cities.assign(
        without=cities.population_2021 * (1 - cities.pct_residents_within_400m_frequent_weekday / 100)
    )
    top = cities.nlargest(10, "without").iloc[::-1]
    without = cities.set_index("city").without
    surrey, vancouver = without["Surrey"], without["Vancouver"]

    fig, ax = plt.subplots(figsize=(11, 6.2))
    colours = [ORANGE if city == "Surrey" else GREY for city in top.city]
    ax.barh(top.city, top.without, color=colours, height=0.68)
    for y, row in enumerate(top.itertuples()):
        ax.text(
            row.without + 3000,
            y,
            f"{round(row.without, -3):,.0f}  ({100 - row.pct_residents_within_400m_frequent_weekday:.0f}% of the city)",
            va="center",
            fontsize=9.5,
            color=TEXT,
            path_effects=HALO,
        )
    ax.set_xlim(0, top.without.max() * 1.4)
    ax.xaxis.set_major_formatter(thousands)
    ax.set_xlabel("Residents without frequent transit nearby")
    light_axes(ax, "x")
    finish(
        fig,
        "02_people_without_frequent_transit.png",
        f"{surrey / 1000:,.0f},000 people in Surrey lack frequent transit, "
        f"{surrey / vancouver:.1f} times as many as in Vancouver",
        "Residents with no frequent transit nearby, in the ten cities with the most.",
    )


def fig_access_by_density():
    """03: Vancouver and Surrey compared at the same density."""
    table = pd.read_csv(PROCESSED / "access_by_density.csv")
    bands = list(dict.fromkeys(table.density_band))
    wide = table.pivot(index="density_band", columns="area", values="pct_residents_frequent").reindex(bands)

    fig, ax = plt.subplots(figsize=(11, 5.6))
    x = np.arange(len(bands))
    for area, colour in [("Vancouver", BLUE), ("Surrey", ORANGE)]:
        ax.plot(x, wide[area], marker="o", ms=7, lw=2.6, color=colour)
        ax.text(
            x[-1] + 0.12, wide[area].iloc[-1], area, color=colour, va="center", fontsize=11, fontweight="bold"
        )
    ax.fill_between(x, wide.Surrey, wide.Vancouver, color=LIGHT_GREY, alpha=0.5, lw=0, zorder=0)

    # Label the widest gap, skipping the two least dense groups.
    gap = (wide.Vancouver - wide.Surrey)[bands[2:]]
    band = gap.idxmax()
    i = bands.index(band)
    ax.annotate(
        "",
        xy=(i, wide.Surrey[band] + 2),
        xytext=(i, wide.Vancouver[band] - 2),
        arrowprops={"arrowstyle": "<->", "color": TEXT, "lw": 1},
    )
    ax.text(
        i + 0.07,
        (wide.Vancouver[band] + wide.Surrey[band]) / 2 + 5,
        f"{wide.Vancouver[band]:.0f}% vs {wide.Surrey[band]:.0f}%\nat the same density",
        fontsize=10,
        color=TEXT,
        fontweight="bold",
        va="center",
    )

    ax.set_xticks(x)
    ax.set_xticklabels(bands)
    ax.set_xlim(-0.3, len(bands) - 0.1)
    ax.set_ylim(0, 100)
    ax.yaxis.set_major_formatter(PercentFormatter(decimals=0))
    ax.set_xlabel("How dense the neighbourhood is (residents per km²)")
    ax.set_ylabel("Residents with frequent transit nearby")
    light_axes(ax)
    finish(
        fig,
        "03_same_density_less_transit.png",
        "Even at the same density, Surrey residents are less likely to have frequent transit",
        "Share of residents with frequent transit nearby, comparing neighbourhoods that are equally crowded",
    )


def fig_access_by_hour():
    """a3: share of people with a frequent bus or train nearby, hour by hour, on weekdays."""
    table = pd.read_csv(PROCESSED / "hourly_access.csv")
    table = table[(table.daytype == "weekday") & (table.hour >= 5) & (table.hour <= 25)]
    weekday = table.set_index("hour").pct_residents_frequent
    afternoon, night = 17, 22  # 5 PM and 10 PM

    fig, ax = plt.subplots(figsize=(11, 5.6))
    ax.plot(weekday.index, weekday, color=BLUE, lw=2.8)
    ax.fill_between(weekday.index, weekday, color=BLUE, alpha=0.1, lw=0)
    for hour, colour, offset, align in [
        (afternoon, BLUE, (0, 12), "center"),
        (night, ORANGE, (12, 8), "left"),
    ]:
        ax.plot(hour, weekday[hour], "o", color=colour, ms=9, zorder=3)
        ax.annotate(
            f"{hour_label(hour)}: {weekday[hour]:.0f} out of 100 people",
            (hour, weekday[hour]),
            xytext=offset,
            textcoords="offset points",
            fontsize=11,
            color=colour,
            fontweight="bold",
            ha=align,
        )

    ticks = range(5, 26, 2)
    ax.set_xticks(ticks)
    ax.set_xticklabels([hour_label(h) for h in ticks])
    ax.set_xlim(4.7, 27)
    ax.set_ylim(0, 100)
    ax.yaxis.set_major_formatter(PercentFormatter(decimals=0))
    ax.set_ylabel("Share of people with a\nfrequent bus or train nearby")
    ax.set_xlabel("Time of day (weekdays)")
    light_axes(ax)
    finish(
        fig,
        "a3_frequent_transit_by_hour.png",
        "Fewer people have a frequent bus or train nearby at night",
        f"At 5 PM, {weekday[afternoon]:.0f} out of 100 people live within a 5-minute walk of a stop where a bus or train "
        f"comes every 15 minutes.\nBy 10 PM, that drops to {weekday[night]:.0f} out of 100, because buses run less often.",
        source=SOURCE_BOTH,
    )


def fig_peak_vs_evening(cities):
    """a4: stops with frequent service, morning rush and evening, by city."""
    stops = pd.read_csv(PROCESSED / "stop_metrics.csv")
    stops = stops[stops.city.isin(cities.city)]

    def pct_frequent(per_hour):
        return 100 * (per_hour >= FREQUENT_PER_HOUR).mean()

    shares = (
        stops.groupby("city")
        .agg(peak=("weekday_am_peak_per_hr", pct_frequent), eve=("weekday_evening_per_hr", pct_frequent))
        .reset_index()
    )
    shares["drop"] = shares.peak - shares.eve
    shares = shares.sort_values("drop")
    shares.round(1).to_csv(PROCESSED / "peak_vs_evening_by_city.csv", index=False)

    fig, ax = plt.subplots(figsize=(11, 7.2))
    y = np.arange(len(shares))
    ax.hlines(y, shares.eve, shares.peak, color=LIGHT_GREY, lw=3.5, zorder=1)
    dot = {"s": 70, "zorder": 3, "edgecolor": "white", "linewidth": 1.2}
    ax.scatter(shares.peak, y, color=BLUE, label="Morning rush, 7–9 AM", **dot)
    ax.scatter(shares.eve, y, color=ORANGE, label="Evening, 7–10 PM", **dot)
    for yi, row in zip(y, shares.itertuples()):
        ax.text(102, yi, f"{row.peak:.0f}% → {row.eve:.0f}%", va="center", fontsize=9, color=TEXT)
    ax.text(102, len(shares) - 0.3, "Morning → evening", fontsize=8.5, color=SUBTITLE, va="bottom")

    ax.set_yticks(y)
    ax.set_yticklabels(shares.city)
    ax.set_xlim(0, 120)
    ax.set_xticks(range(0, 101, 20))
    ax.set_ylim(-0.6, len(shares) + 0.2)
    ax.xaxis.set_major_formatter(PercentFormatter(decimals=0))
    ax.set_xlabel("Stops with a bus or train every 15 minutes (weekdays)")
    light_axes(ax, "x")
    ax.legend(loc="lower right", bbox_to_anchor=(0.83, 0), fontsize=9.5)
    finish(
        fig,
        "a4_peak_vs_evening_by_city.png",
        "In most cities, far fewer stops have frequent service in the evening",
        "Share of stops with a bus or train every 15 minutes on average, morning rush vs evening. "
        "Biggest drops at the top.",
        source=SOURCE_GTFS,
    )


def city_labels(ax, municipalities, names, extent_x):
    """Write city names on a map."""
    for name in names:
        point = municipalities[municipalities.CSDNAME == name].dissolve().representative_point().iloc[0]
        if extent_x[0] < point.x < extent_x[1]:
            ax.text(
                point.x,
                point.y,
                name.upper(),
                fontsize=8,
                color="#444444",
                ha="center",
                fontweight="bold",
                path_effects=HALO,
                zorder=6,
            )


def fig_map_last_departure(municipalities):
    """a5: map of when the last weekday bus or train leaves each stop."""
    stops = gpd.read_file(PROCESSED / "stops_with_metrics.geojson").to_crs(METRES_CRS)
    extent_x = (MAP_X[0] - 6000, MAP_X[1] + 9000)  # wider, to fit Maple Ridge
    extent_y = (MAP_Y[0] - 2500, MAP_Y[1] - 1000)
    counts = {
        "After midnight": (stops.weekday_last >= 24).sum(),
        "10 PM to midnight": ((stops.weekday_last >= 22) & (stops.weekday_last < 24)).sum(),
        "Before 10 PM": (stops.weekday_last < 22).sum(),
    }  # counts every stop, including a few off the edge of the map
    stops = stops.cx[extent_x[0] : extent_x[1], extent_y[0] : extent_y[1]]
    classes = [
        (stops.weekday_last >= 24, LIGHT_BLUE, 2.5, "After midnight"),
        ((stops.weekday_last >= 22) & (stops.weekday_last < 24), BLUE, 3.5, "10 PM to midnight"),
        (stops.weekday_last < 22, ORANGE, 9, "Before 10 PM"),
    ]

    fig, ax = plt.subplots(figsize=(12, 8.6))
    municipalities.plot(ax=ax, color="#f5f5f5", edgecolor="#bdbdbd", linewidth=0.6)
    for zorder, (mask, colour, size, label) in enumerate(classes, start=2):
        subset = stops[mask]
        ax.scatter(
            subset.geometry.x,
            subset.geometry.y,
            s=size,
            color=colour,
            zorder=zorder,
            linewidths=0,
            label=f"{label}  ({counts[label]:,} stops)",
        )
    city_labels(
        ax,
        municipalities,
        [
            "Vancouver",
            "North Vancouver",
            "Burnaby",
            "Coquitlam",
            "Surrey",
            "Maple Ridge",
            "White Rock",
            "Delta",
            "West Vancouver",
            "Richmond",
            "Langley",
        ],
        extent_x,
    )
    ax.set_xlim(*extent_x)
    ax.set_ylim(*extent_y)
    ax.set_axis_off()
    ax.legend(
        loc="lower right",
        title="Last weekday departure",
        title_fontsize=10,
        fontsize=9.5,
        markerscale=2,
        frameon=True,
        facecolor="white",
        edgecolor="none",
    )
    early = counts["Before 10 PM"]
    finish(
        fig,
        "a5_map_last_departure.png",
        f"At 1 in {sum(counts.values()) / early:.0f} stops, the last weekday bus leaves before 10 PM",
        "Each dot is a stop, coloured by when its last bus or train leaves. Many early finishes are in Maple Ridge, "
        "White Rock, South Delta\nand the North Shore.",
        source=SOURCE_GTFS,
    )


def fig_map_underserved(municipalities):
    """04: map of busy neighbourhoods without frequent transit, with the five largest areas named."""
    das = gpd.read_file(PROCESSED / "da_access.geojson").to_crs(METRES_CRS)
    clusters = gpd.read_file(PROCESSED / "underserved_clusters.geojson").to_crs(METRES_CRS)
    top = clusters.sort_values("population", ascending=False).head(len(CLUSTER_NAMES))

    populated = das[das["pop"] > 0]
    has_frequent = populated.weekday_frequent_400m.astype(bool)
    no_frequent_colour = "#d9d9d9"

    # The second map zooms in on the five largest areas.
    x0, y0, x1, y1 = top.total_bounds
    zoom_x = (x0 - 2500, x1 + 2500)
    zoom_y = (y0 - 6500, y1 + 6500)

    fig, (overview, zoom) = plt.subplots(1, 2, figsize=(16, 8.4), gridspec_kw={"width_ratios": [1.2, 1]})
    for ax in (overview, zoom):
        populated[has_frequent].plot(ax=ax, color=BLUE, linewidth=0)
        populated[~has_frequent].plot(ax=ax, color=no_frequent_colour, linewidth=0)
        clusters.plot(ax=ax, color=ORANGE, linewidth=0, zorder=4)
        municipalities.boundary.plot(ax=ax, color="#8c8c8c", linewidth=0.5, zorder=3)
        ax.set_axis_off()

    overview.set_xlim(*MAP_X)
    overview.set_ylim(*MAP_Y)
    overview.add_patch(
        Rectangle(
            (zoom_x[0], zoom_y[0]),
            zoom_x[1] - zoom_x[0],
            zoom_y[1] - zoom_y[0],
            fill=False,
            edgecolor=TEXT,
            lw=1.2,
            ls="--",
            zorder=5,
        )
    )
    city_labels(
        overview,
        municipalities,
        ["Vancouver", "Burnaby", "Richmond", "Coquitlam", "Surrey", "Langley"],
        MAP_X,
    )
    overview.set_title("Metro Vancouver", loc="left", fontsize=11, color=TEXT)

    for rank, (shape, name, population, offset) in enumerate(
        zip(top.geometry, CLUSTER_NAMES, top.population, CLUSTER_LABEL_OFFSETS), start=1
    ):
        point = shape.representative_point()
        zoom.annotate(
            f"{rank}. {name}\n{round(population, -2):,.0f} residents",
            (point.x, point.y),
            xytext=offset,
            textcoords="offset points",
            ha="center",
            fontsize=9.5,
            color=TEXT,
            zorder=7,
            arrowprops={"arrowstyle": "-", "color": TEXT, "lw": 0.8},
            bbox={"boxstyle": "round,pad=0.3", "fc": "white", "ec": ORANGE, "lw": 0.8, "alpha": 0.95},
        )
    zoom.set_xlim(*zoom_x)
    zoom.set_ylim(*zoom_y)
    zoom.set_title("Surrey and North Delta: the five largest areas", loc="left", fontsize=11, color=TEXT)

    overview.legend(
        handles=[
            Patch(color=BLUE, label="Frequent transit nearby"),
            Patch(color=no_frequent_colour, label="No frequent transit nearby"),
            Patch(color=ORANGE, label="Busy neighbourhood with no frequent transit"),
        ],
        loc="lower left",
        fontsize=9.5,
        frameon=True,
        facecolor="white",
        edgecolor="none",
    )
    total = das.loc[is_underserved(das), "pop"].sum()
    finish(
        fig,
        "04_where_frequent_transit_is_missing.png",
        f"{round(total, -3):,.0f} people live in busy neighbourhoods without frequent transit",
        "Busy = denser than half of the region's neighbourhoods. "
        "The biggest areas without frequent transit are in Surrey and North Delta.",
    )


def fig_underserved_clusters():
    """a6: the ten largest busy areas without frequent transit."""
    clusters = pd.read_csv(PROCESSED / "underserved_clusters.csv").head(10).reset_index(drop=True)
    labels = []
    for i, row in clusters.iterrows():
        place = short_stop_name(row.stop_name)
        labels.append(f"{CLUSTER_NAMES[i]} ({place})" if i < len(CLUSTER_NAMES) else f"Near {place}")
    clusters["label"] = [f"{label}\n{city}" for label, city in zip(labels, clusters.city)]
    south_of_fraser = clusters.city.isin(["Surrey", "Delta"])

    fig, ax = plt.subplots(figsize=(11, 7))
    y = np.arange(len(clusters))[::-1]
    ax.barh(y, clusters.population, color=np.where(south_of_fraser, ORANGE, GREY), height=0.68)
    for yi, row in zip(y, clusters.itertuples()):
        ax.text(
            row.population + 300,
            yi + 0.13,
            f"{round(row.population, -2):,.0f} residents",
            va="center",
            fontsize=9.5,
            path_effects=HALO,
        )
        ax.text(
            row.population + 300,
            yi - 0.2,
            f"{row.dist_to_frequent_m / 1000:.1f} km to the nearest frequent stop",
            va="center",
            fontsize=8.5,
            color="#777777",
            path_effects=HALO,
        )
    ax.set_yticks(y)
    ax.set_yticklabels(clusters.label, fontsize=9)
    ax.set_xlim(0, clusters.population.max() * 1.45)
    ax.xaxis.set_major_formatter(thousands)
    ax.set_xlabel("Residents (2021 Census)")
    light_axes(ax, "x")
    ax.legend(
        handles=[Patch(color=ORANGE, label="Surrey or Delta"), Patch(color=GREY, label="Elsewhere")],
        loc="lower right",
        fontsize=9.5,
    )
    top5 = clusters.population.head(5).sum()
    finish(
        fig,
        "a6_largest_gaps.png",
        "The five largest areas without frequent transit are in Surrey and North Delta",
        f"The ten largest busy areas without frequent transit. The top five are home to {round(top5, -2):,.0f} people.\n"
        "Busy = denser than half of the region's neighbourhoods.",
    )


def fig_sensitivity():
    """a7: Vancouver and Surrey when the walking distance or the frequency is changed."""
    table = pd.read_csv(PROCESSED / "sensitivity.csv")
    by_distance = table[table.per_hour == FREQUENT_PER_HOUR].sort_values("distance_m")
    by_frequency = table[table.distance_m == WALK_DISTANCE_M].sort_values("per_hour", ascending=False)

    fig, axes = plt.subplots(1, 2, figsize=(13, 5.6), sharey=True)
    panels = [
        (axes[0], by_distance, "distance_m", WALK_DISTANCE_M, "If we change the walking distance"),
        (axes[1], by_frequency, "per_hour", FREQUENT_PER_HOUR, "If we change how often buses must come"),
    ]
    for ax, rows, column, used, title in panels:
        options = list(rows[column].unique())
        x = np.arange(len(options))
        used_x = options.index(used)
        ax.axvspan(used_x - 0.4, used_x + 0.4, color=LIGHT_GREY, alpha=0.45, lw=0, zorder=0)
        ax.text(used_x, 2, "Used in\nthis project", ha="center", va="bottom", fontsize=9, color=SUBTITLE)
        for area, colour in [("Vancouver", BLUE), ("Surrey", ORANGE)]:
            values = rows[rows.area == area].pct_residents.to_numpy()
            ax.plot(x, values, marker="o", ms=7, lw=2.6, color=colour, label=area)
            for xi, value in zip(x, values):
                ax.annotate(
                    f"{value:.0f}%",
                    (xi, value),
                    xytext=(0, 9),
                    textcoords="offset points",
                    ha="center",
                    fontsize=9.5,
                    color=colour,
                    fontweight="bold",
                )
        ax.set_xticks(x)
        ax.set_xlim(-0.5, len(options) - 0.5)
        ax.set_title(title, loc="left", fontsize=11, color=TEXT)
        light_axes(ax)

    axes[0].set_xticklabels([f"{d} m" for d in by_distance.distance_m.unique()])
    axes[0].set_xlabel("Longest walk to the stop (with a bus or train every 15 minutes)")
    axes[1].set_xticklabels(by_frequency.frequency.unique())
    axes[1].set_xlabel(f"Bus or train at least this often (within {WALK_DISTANCE_M} m)")
    axes[0].set_ylim(0, 110)
    axes[0].set_yticks(range(0, 101, 20))
    axes[0].yaxis.set_major_formatter(PercentFormatter(decimals=0))
    axes[0].set_ylabel("Residents who would count as\nhaving frequent transit")
    axes[0].legend(loc="lower right", fontsize=10)
    finish(
        fig,
        "a7_sensitivity.png",
        "Vancouver stays well ahead of Surrey even if we define frequent transit differently",
        "Share of residents with frequent transit nearby, 6 AM to 9 PM on weekdays, under stricter and looser definitions",
        source=SOURCE_BOTH,
    )


def main():
    apply_style()
    # Clear old charts first, so renamed ones don't linger.
    for old in FIGURES.glob("*.png"):
        old.unlink()

    cities = pd.read_csv(PROCESSED / "city_summary.csv")
    cities = cities[
        (cities.population_2021 >= MIN_CITY_POPULATION) & (cities.city != "First Nations reserves")
    ]
    municipalities = gpd.read_file(CSD_GEOJSON).to_crs(METRES_CRS)

    # Main charts.
    fig_access_by_city(cities)
    fig_people_without(cities)
    fig_access_by_density()
    fig_map_underserved(municipalities)

    # Extra charts.
    fig_service_calendar()
    fig_trips_by_hour()
    fig_access_by_hour()
    fig_peak_vs_evening(cities)
    fig_map_last_departure(municipalities)
    fig_underserved_clusters()
    fig_sensitivity()
    print(f"Saved {len(list(FIGURES.glob('*.png')))} charts")


if __name__ == "__main__":
    main()
