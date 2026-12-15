"""The rules behind every number in the project.

Change a value here, then run `python src/run_all.py` to update the results.
"""

# A stop is "frequent" if it has at least this many departures in every hour of the window below.
FREQUENT_PER_HOUR = 4  # one every 15 minutes
FREQUENT_WINDOW_START = {"weekday": 6, "saturday": 7, "sunday": 8}  # weekend service starts later
FREQUENT_WINDOW_END = 21  # 9 PM

# Longest walk to a stop, in a straight line. About 5 minutes.
WALK_DISTANCE_M = 400

# A neighbourhood is "busy" if it is denser than this share of neighbourhoods (0.5 = half).
BUSY_DENSITY_QUANTILE = 0.5

# Smaller cities are left off the city charts.
MIN_CITY_POPULATION = 15_000

# Map coordinate systems.
METRES_CRS = 26910  # for measuring distances and areas
LAT_LON_CRS = 4326  # for saving map files
