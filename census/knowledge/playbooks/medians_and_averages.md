# Medians, typical values, and averages for a state, county, or the US

Use for: median, average, mean, typical, middle, income, household income, rent, home value, house price, earnings, wages, salary, pay, commute time, travel time, age.

A median column such as `B19013e1` (median household income), `B25064e1` (median gross rent),
`B25077e1` (median home value), `B20002`/`B20017` (median earnings), or `B01002e1` (median age)
holds one value per block group. Never average, sum, or take the median of those values.

## Median: call census_median

census_median sums a bracket table across the place and interpolates the median.

| Question | table_number | group |
|---|---|---|
| Median household income | `B19001` (or census_metric median_household_income) | |
| Median gross rent | `B25063` | |
| Median home value | `B25075` | |
| Median earnings of men or women | `B20001` | `Male` or `Female` |
| Median travel time to work | `B08303` | |
| Median age | `B01001` | `Male` or `Female`, or none for everyone |

Example: `census_median(table_number="B25063", place="Travis County")`.
Say the result is estimated from the bracket table.

## Mean: aggregate divided by count

An aggregate column is a total, such as all household income in the block group. The mean is
the sum of the aggregate over the sum of the count. Aggregates are empty (NULL) in many block
groups, so take both sums only over block groups where the aggregate is not NULL, and report
the share of the count those block groups cover. Below about 80 percent coverage, give the
median from census_median instead and say the average is not reliable for this place.

| Mean | Aggregate | Count |
|---|---|---|
| Household income | `B19025e1` in `"2020_CBG_B19"` | `B19001e1` households |
| Gross rent | `B25065e1` in `"2020_CBG_B25"` | `B25063e2` renter units paying cash rent |
| Earnings, men / women | `B20003e2` / `B20003e5` in `"2020_CBG_B20"` | `B20001e2` / `B20001e23` |
| Travel time to work | `B08135e1` in `"2020_CBG_B08"` | `B08303e1` workers not working from home |
| Per capita income | `B19313e1` in `"2020_CBG_B19"` | `B01003e1` people |

Mean gross rent in Travis County (state 48, county 453):

```sql
SELECT SUM("B25065e1") / SUM(IFF("B25065e1" IS NOT NULL, "B25063e2", NULL)) AS MEAN_GROSS_RENT,
       SUM(IFF("B25065e1" IS NOT NULL, "B25063e2", 0)) / SUM("B25063e2") AS COVERAGE
FROM "2020_CBG_B25"
WHERE CENSUS_BLOCK_GROUP LIKE '48453%'
```

When the aggregate and the count are in different physical tables, join them on
`CENSUS_BLOCK_GROUP` and use the same IFF pattern.
