# Educational attainment for a state or county

Use for: education, degree, bachelor, college, high school, graduate, attainment, schooling.

Educational attainment is census table `B15003` (for the population 25 and older), stored in
`"2020_CBG_B15"`. The universe is people aged 25 and older, so do not mix it with total
population.

- `B15003e1` population 25 and older (the denominator)
- A bachelor's degree or higher is the sum of `B15003e22` (bachelor's), `B15003e23`
  (master's), `B15003e24` (professional school), and `B15003e25` (doctorate).

Share with a bachelor's degree or higher is a ratio of sums across block groups.

New York is state FIPS 36. Block groups in New York start with `36`.

```sql
SELECT 100.0 * (SUM("B15003e22") + SUM("B15003e23") + SUM("B15003e24") + SUM("B15003e25"))
       / NULLIF(SUM("B15003e1"), 0) AS BACHELORS_OR_HIGHER_PCT
FROM "2020_CBG_B15"
WHERE CENSUS_BLOCK_GROUP LIKE '36%'
```

Confirm the variable meanings with get_table_for_variable if unsure. Report the share as a
percent of people aged 25 and older, a 2020 ACS five-year estimate (2016-2020).
