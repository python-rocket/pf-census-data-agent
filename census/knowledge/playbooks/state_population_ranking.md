# Ranking and comparing states or counties by population

Use for: rank, ranking, largest, biggest, smallest, most, fewest, compare, comparison, population, top.

Use this for "which state has the highest population", "the five largest states",
"which county in California has the most people", or "compare California and Texas".
These are not single-place questions, so do not use census_metric. Sum with run_sql and order.

Population is `B01001e1` in `"2020_CBG_B01"`. Sum it across block groups, grouped by the
geography prefix. The first two characters of `CENSUS_BLOCK_GROUP` are the state FIPS.

Rank all states by population:

```sql
SELECT LEFT(CENSUS_BLOCK_GROUP, 2) AS STATE_FIPS,
       SUM("B01001e1") AS POPULATION
FROM "2020_CBG_B01"
GROUP BY LEFT(CENSUS_BLOCK_GROUP, 2)
ORDER BY POPULATION DESC
LIMIT 10
```

Map STATE_FIPS to the state name with the FIPS list in your instructions (06 is California,
48 is Texas). Report the top state and its figure in plain language.

Compare two states, California (06) and Texas (48):

```sql
SELECT LEFT(CENSUS_BLOCK_GROUP, 2) AS STATE_FIPS,
       SUM("B01001e1") AS POPULATION
FROM "2020_CBG_B01"
WHERE CENSUS_BLOCK_GROUP LIKE '06%' OR CENSUS_BLOCK_GROUP LIKE '48%'
GROUP BY LEFT(CENSUS_BLOCK_GROUP, 2)
ORDER BY POPULATION DESC
```

Rank counties inside one state, for example counties in California (06):

```sql
SELECT LEFT(CENSUS_BLOCK_GROUP, 5) AS COUNTY_FIPS,
       SUM("B01001e1") AS POPULATION
FROM "2020_CBG_B01"
WHERE CENSUS_BLOCK_GROUP LIKE '06%'
GROUP BY LEFT(CENSUS_BLOCK_GROUP, 5)
ORDER BY POPULATION DESC
LIMIT 10
```

Resolve the county FIPS to a name with `"2020_METADATA_CBG_FIPS_CODES"`. These are 2020 ACS
five-year estimates (2016-2020), not the decennial census count.
