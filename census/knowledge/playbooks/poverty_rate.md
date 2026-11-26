# Poverty rate for a state or county

Use for: poverty, poor, below poverty level, poverty rate.

Poverty status is census table `B17001` (poverty status in the past 12 months by sex by age),
stored in `"2020_CBG_B17"`. The universe is the population for whom poverty status is
determined, not the whole population.

- `B17001e1` population for whom poverty status is determined (the denominator)
- `B17001e2` income in the past 12 months below the poverty level (the numerator)

The poverty rate is a ratio of sums across block groups.

Mississippi is state FIPS 28. Block groups in Mississippi start with `28`.

```sql
SELECT 100.0 * SUM("B17001e2") / NULLIF(SUM("B17001e1"), 0) AS POVERTY_RATE_PCT
FROM "2020_CBG_B17"
WHERE CENSUS_BLOCK_GROUP LIKE '28%'
```

Confirm the variable meanings with get_table_for_variable if unsure. Report the rate as a
percent, a 2020 ACS five-year estimate (2016-2020). For a county, filter on the five-character
prefix instead.
