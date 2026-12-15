# Who gets good transit in Metro Vancouver, and who doesn't?

_TransLink's fall 2026 schedule compared with the 2021 Census_

## What "frequent transit" means

Good transit here means **frequent transit**: a bus or train **at least every 15 minutes from 6 AM to 9 PM on weekdays, at a stop within a 5-minute walk (400 m) of home.** At that frequency you can show up without checking a timetable. TransLink uses the same standard for its Frequent Transit Network.

Almost everyone in the region (86%) lives within a 5-minute walk of _a_ bus stop. The real question is whether the bus comes often enough to count on.

## What was found

### 1. About half the region has frequent transit

**52% of Metro Vancouver residents have frequent transit.** It depends a lot on the city: **85% in Vancouver**, **43% in Surrey**, **15% in Maple Ridge** and **6% in the Township of Langley**.

![Frequent transit by city](figures/01_frequent_transit_by_city.png)

### 2. Surrey has the most people without frequent transit

**322,000 Surrey residents have no frequent transit nearby.** That's more than any other city, and over three times as many as Vancouver (99,000). The two cities are close in size (568,000 and 662,000 people), but most of Surrey is left out.

![People without frequent transit](figures/02_people_without_frequent_transit.png)

### 3. Density alone doesn't explain it

The usual reason given is that Surrey is more spread out, and frequent buses go where people are packed in. To test that, we compared neighbourhoods with the _same_ number of people per km². In neighbourhoods with 6,000 to 8,000 people per km², **88% of Vancouver residents have frequent transit. In Surrey it's 51%.** Surrey is behind Vancouver at every density level.

![Same density, less transit](figures/03_same_density_less_transit.png)

### 4. 382,000 people live in busy neighbourhoods without frequent transit

A busy neighbourhood here is one that is denser than half the region's neighbourhoods. That's dense enough to support frequent buses. **382,000 people live in busy neighbourhoods with no frequent transit nearby.** The five biggest of these areas are all in Surrey and North Delta. Together they're home to about 74,500 people:

| #   | Neighbourhood | Residents | Main bus routes there today |
| --- | ------------- | --------- | --------------------------- |
| 1   | Clayton       | 26,600    | 370, 372                    |
| 2   | East Newton   | 16,200    | 342, 364                    |
| 3   | North Delta   | 11,400    | 312, 316                    |
| 4   | West Newton   | 11,300    | 364                         |
| 5   | Newton        | 9,000     | 325, 341                    |

![Where frequent transit is missing](figures/04_where_frequent_transit_is_missing.png)

## Recommendation

**Spend the next round of added bus service on running routes south of the Fraser every 15 minutes all day. Start with Clayton and Newton.** The main routes in Clayton and Newton already exist (370, 372, 342, 364, 325 and 341). They just don't run often enough.

Running all eight routes in the table every 15 minutes would reach about 52,000 of the 74,500 people in these five areas. Most of the rest live more than 400 m from any bus stop today, so they would need new or rerouted service. West Newton needs this most: only about a third of its residents are within 400 m of route 364.

## Also worth knowing

- **Frequent service drops off in the evening.** At 5 PM on a weekday, 75 out of 100 people live within a 5-minute walk of a stop where a bus or train comes every 15 minutes. By 10 PM, that drops to 45 out of 100. This hits shift workers and students hardest. ([chart](figures/a3_frequent_transit_by_hour.png), [by city](figures/a4_peak_vs_evening_by_city.png), [map of early last buses](figures/a5_map_last_departure.png))
- **The results hold under other definitions.** With a walking distance anywhere from 200 m to 800 m, or a frequency anywhere from every 10 to every 30 minutes, Vancouver stays well ahead of Surrey. ([chart](figures/a7_sensitivity.png))

More charts are in [figures/](figures/): the service calendar (a1), trips by hour (a2) and the ten biggest gaps (a6).

## How it was measured

1. **How often buses come at each stop.** Using TransLink's published schedule, we counted departures in each hour at each of the region's 8,672 stops, with all routes at a stop added together. A stop counts as frequent if it has 4 or more departures in every hour from 6 AM to 9 PM on a typical weekday (Wednesday 18 November 2026).
2. **Who lives near each stop.** Statistics Canada splits the region into 3,590 small areas of a few hundred people each (called _dissemination areas_). We treat each one as a neighbourhood. A neighbourhood has frequent transit if a frequent stop is within 400 m.
3. **Count people, not places.** Every percentage is a share of residents, using 2021 Census population.

## Caveats

- **Planned schedule only.** Delays and cancellations aren't counted.
- **Straight-line distance.** The 400 m is measured as the crow flies. Real walks are longer, especially in suburbs with winding streets and cul-de-sacs. So the suburban gaps are, if anything, bigger than shown.
- **2021 population.** Fast-growing areas like Clayton have more people now than the Census shows.
- **Routes at the same stop are added together.** Two routes every 30 minutes at one stop count as every 15 minutes, even if they go to different places.
- **Neighbourhood names were picked by hand** from nearby street names.

## What's in this repo

- [who_gets_good_transit.ipynb](who_gets_good_transit.ipynb): the same story, step by step, with code
- [figures/](figures/): all the charts and maps
- [data/](data/): the result tables, with [notes on what each file shows](data/DATA_NOTES.md)
- [src/](src/): the Python scripts behind the numbers

## Data sources

- TransLink schedule data (GTFS), version 26SEP_20261211 (https://www.translink.ca/about-us/doing-business-with-translink/app-developer-resources/gtfs/gtfs-data)
- Statistics Canada, 2021 Census boundary files and table 98-10-0015-01 (population)
- TransLink Frequent Transit Network standard (https://translink.ca/plans-and-projects/projects/frequent-transit-network)
