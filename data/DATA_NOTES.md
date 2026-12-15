# Data notes

## Where the data comes from
- **Bus and train schedule:** [TransLink](https://gtfs-static.translink.ca/gtfs/google_transit.zip), fall 2026 (7 Sep 2026 to 3 Jan 2027), version `26SEP_20261211`. Downloaded 13 Dec 2026.
- **Population and map boundaries:** Statistics Canada, 2021 Census.

The original downloads are too large to include here.

## What each file shows
| File | What's in it |
|---|---|
| `city_summary.csv` | Results for each city |
| `da_access.csv` | Results for each small census area (the "neighbourhoods" in the README) |
| `underserved_clusters.csv` | Busy areas without frequent transit, largest first |
| `access_by_density.csv` | Frequent transit by how dense the neighbourhood is |
| `hourly_access.csv` | Frequent transit by hour of the day |
| `sensitivity.csv` | Results with other walking distances and frequencies |
| `peak_vs_evening_by_city.csv` | Stops with frequent service, morning rush vs evening |
| `stop_metrics.csv` | Service at each stop |
| `stop_hourly_departures.csv` | Departures per hour at each stop |
| `daily_service.csv` | Trips on each date, with holidays marked |
| `trips_by_hour.csv` | Trips per hour on a weekday, Saturday and Sunday |
| `trips_by_route_daytype.csv` | Trips per route on a weekday, Saturday and Sunday |
| `file_inventory.csv` | List of the tables in TransLink's download |

Files ending in `.geojson` are map versions, for use in mapping software.

## A typical day
| Day | Total trips | Bus | SkyTrain | SeaBus | West Coast Express |
|---|---|---|---|---|---|
| Weekday (18 Nov) | 25,705 | 23,470 | 2,061 | 164 | 10 |
| Saturday (21 Nov) | 19,384 | 17,633 | 1,617 | 134 | 0 |
| Sunday (22 Nov) | 17,302 | 15,728 | 1,460 | 114 | 0 |

All results use these three days, a normal week with no holidays.

## Good to know
- **A trip** is one bus or train going one way along its route.
- **Times past midnight** are written as 24:00, 25:00 and so on. 25:00 means 1 AM.
- **HandyDART** isn't counted, because the schedule lists no stops for it.
- **Delays and cancellations** aren't included. This is the planned schedule.
