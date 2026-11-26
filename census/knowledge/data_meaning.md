# What the data means

This Snowflake database holds SafeGraph's US Open Census statistics. Rows are geographic areas, not individual people or households.

Topics include population, age, sex, race, income, poverty, education, employment, housing, household composition, language, citizenship, and commuting. One variable is one defined measurement for one area.

## Releases in this account

Only these releases are loaded:

- 2020 ACS tables, named `2020_*`. The 2020 ACS is a five-year estimate for 2016–2020, not a count taken only in 2020. This is the default release.
- 2019 ACS tables, named `2019_*`. That release covers 2015–2019. The two windows overlap, so a difference is not a one-year change.
- 2020 Decennial Census redistricting tables, named `2020_REDISTRICTING_*`. These are census counts, not ACS estimates. Do not mix them into an ACS answer.

2016, 2017, and 2018 ACS releases are not in this database.

## Geography

The row is a census block group, not a census block. Hierarchy: United States, state, county, census tract, census block group, census block.

`CENSUS_BLOCK_GROUP` is a 12-character string. Keep it a string so leading zeroes survive.

| Digits | Meaning | Example `060371011101` |
|---|---|---|
| 1–2 | State FIPS | `06` California |
| 3–5 | County FIPS | `037` Los Angeles County |
| 6–11 | Census tract | `101110` |
| 12 | Block group | `1` |

A state or county question sums the block groups whose ids start with that prefix. California is `06`. Texas is `48`. Los Angeles County is `06037`. A question about the whole United States sums every block group and does not filter `CENSUS_BLOCK_GROUP`. Cities and ZIP codes do not match a simple prefix. Say so instead of guessing a filter.

State names are not in the data tables. `"2020_METADATA_CBG_FIPS_CODES"` has `STATE` as a two-letter code (`CA`), `STATE_FIPS`, `COUNTY` (for example `Los Angeles County`), and `COUNTY_FIPS` as three digits. The county prefix is `STATE_FIPS || COUNTY_FIPS`.

## Topic, census table, variable, value

These are four different things.

- Topic: a category such as Income. It is not a numeric column.
- Census table (`TABLE_NUMBER`): a logical group such as `B19001` or `B01001`. It is not usually its own Snowflake table.
- Variable (`TABLE_ID`): one measurement and one physical column, such as `B01001e1` or `B19013e1`. The `e` is the estimate. The same id with `m` is the margin of error. Do not sum margins as if they were counts.
- Value: the number for that variable on one block-group row in one release.

`TABLE_UNIVERSE` says whether the variable counts people, households, housing units, or a subset such as people aged 25 and older. Do not mix universes.

Counts of the same universe can be summed across block groups. A percentage for a state is the sum of the numerator divided by the sum of the denominator, not the average of block-group percentages. A median, such as median household income `B19013e1`, is not additive. For a state, county, or US median, the census_median tool sums the matching bracket table (`B19001` for household income) and interpolates.

An aggregate, such as aggregate household income `B19025e1`, is a total that can be summed, but it is empty (NULL) where the Census Bureau suppressed it, often in most block groups. A mean is the summed aggregate over the summed count, both taken only on block groups where the aggregate is present.

## Examples already checked against this database

Total population for California, 2020 ACS (2016–2020), is the sum of `B01001e1` on block groups starting with `06`. `B01001e1` means total population. It lives in `"2020_CBG_B01"`.

Households in an income band use `B19001` in `"2020_CBG_B19"`. `B19001e1` is total households. `B19001e2` is households earning less than $10,000. Sum the column. The result is households, not people.

The share of people aged 65 and older uses `B01001` in `"2020_CBG_B01"`: numerator `B01001e20` through `B01001e25` plus `B01001e44` through `B01001e49`, denominator `B01001e1`.

Educational attainment for ages 25 and older is `B15003` in `"2020_CBG_B15"`. A bachelor's degree or higher is `B15003e22` through `B15003e25`, divided by `B15003e1`.

Unemployment in the civilian labor force is `B23025e5` in `"2020_CBG_B23"`.
