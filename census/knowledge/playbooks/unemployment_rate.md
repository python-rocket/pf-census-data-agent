# Unemployment rate for a state or county

Use for: unemployment, unemployed, jobless, employment, labor force, jobs, work.

Employment is in census table `B23025` (employment status for the population 16 and older),
stored in `"2020_CBG_B23"`. The relevant variables are:

- `B23025e3` civilian labor force (the denominator)
- `B23025e5` civilian, unemployed (the numerator)

The unemployment rate is a ratio of sums across block groups, not an average of block-group
rates: sum the unemployed, sum the civilian labor force, then divide.

Ohio is state FIPS 39. Block groups in Ohio start with `39`.

```sql
SELECT 100.0 * SUM("B23025e5") / NULLIF(SUM("B23025e3"), 0) AS UNEMPLOYMENT_RATE_PCT
FROM "2020_CBG_B23"
WHERE CENSUS_BLOCK_GROUP LIKE '39%'
```

Confirm the two variable meanings with get_table_for_variable if unsure. For a county, filter
on the five-character prefix (`STATE_FIPS || COUNTY_FIPS`) instead of the two-character state
prefix. Report the rate as a percent and note it is a 2020 ACS five-year estimate (2016-2020).
