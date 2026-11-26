# Income by race, ethnicity, or sex

Use for: income by race, earnings by sex, gender pay gap, men women, male female, black, white, asian, hispanic, latino, ethnicity, racial income gap.

Race tables end in a letter: A White alone, B Black or African American alone, C American
Indian and Alaska Native alone, D Asian alone, F Some other race alone, G Two or more races,
H White alone not Hispanic or Latino, I Hispanic or Latino. E (Native Hawaiian) is not loaded.

## By race or ethnicity of the householder: mean household income

There is no household income bracket table by race here, so the measure is the mean:
aggregate household income `B19025Xe1` (in `"2020_CBG_B19"`) over households `B11001Xe1`
(in `"2020_CBG_B11"`), with X the race letter. The aggregate is NULL in block groups with few
households of that race, so sum both only where the aggregate is present, and report coverage.

California (06), Black and Hispanic householders:

```sql
SELECT SUM(i."B19025Be1") / SUM(IFF(i."B19025Be1" IS NOT NULL, h."B11001Be1", NULL)) AS MEAN_BLACK,
       SUM(IFF(i."B19025Be1" IS NOT NULL, h."B11001Be1", 0)) / SUM(h."B11001Be1") AS COVERAGE_BLACK,
       SUM(i."B19025Ie1") / SUM(IFF(i."B19025Ie1" IS NOT NULL, h."B11001Ie1", NULL)) AS MEAN_HISPANIC,
       SUM(IFF(i."B19025Ie1" IS NOT NULL, h."B11001Ie1", 0)) / SUM(h."B11001Ie1") AS COVERAGE_HISPANIC
FROM "2020_CBG_B19" i
JOIN "2020_CBG_B11" h USING (CENSUS_BLOCK_GROUP)
WHERE i.CENSUS_BLOCK_GROUP LIKE '06%'
```

Say it is mean household income by race of the householder, and give the coverage. Coverage
below about 80 percent means the mean leans toward places with more households of that race.
`B19013X` and `B19301X` are block-group medians and per capita values: never average them.

## By sex: median earnings

Call census_median with table_number `B20001` and group `Male`, then group `Female`.
The gap is the difference, or women's median as a percent of men's. The universe is people
16 and older with earnings, full-time and part-time together; say so, because part-time work
widens the gap. A bracket table for full-time workers only is not loaded, so a full-time
median cannot be computed above one block group.
