# Commuting: how people get to work and how long it takes

Use for: commute, commuting, travel time, drive, car, transit, bus, train, walk, bike, work from home, remote work, transportation to work.

## How people get to work

`B08301` in `"2020_CBG_B08"`, workers 16 and older. Shares are a ratio of sums over `B08301e1`.

- `B08301e3` drove alone, `B08301e4` carpooled
- `B08301e10` public transportation (excluding taxicab)
- `B08301e18` bicycle, `B08301e19` walked, `B08301e21` worked from home

`B08301e2` (car, truck, or van) is a subtotal of `B08301e3` and `B08301e4`. Check other rows with
variables_in_table B08301.

## How long it takes

Median travel time: census_median with table_number `B08303`. The universe is workers who did
not work from home.

The mean (aggregate `B08135e1` over workers `B08303e1`) is usually not usable: the aggregate is
NULL in most block groups. Miami-Dade reports it for only 9 percent of workers. Give the median,
and give the mean only with its coverage, as in the medians_and_averages playbook.

Share with long commutes, for example an hour or more: (`B08303e12` + `B08303e13`) / `B08303e1`.
