# Racial breakdown for a state or county

Use for: race, racial, ethnicity, white, black, asian, hispanic, latino, diversity, demographic breakdown.

Race is census table `B02001` (race), stored in `"2020_CBG_B02"`. The counts are people.
The main variables are:

- `B02001e1` total population (the denominator)
- `B02001e2` White alone
- `B02001e3` Black or African American alone
- `B02001e4` American Indian and Alaska Native alone
- `B02001e5` Asian alone
- `B02001e6` Native Hawaiian and Other Pacific Islander alone
- `B02001e7` Some other race alone
- `B02001e8` Two or more races

Sum each category across the block groups of the place, then show counts and the share of the
total. Confirm the variable meanings with get_table_for_variable if unsure.

California is state FIPS 06. Block groups in California start with `06`.

```sql
SELECT SUM("B02001e1") AS TOTAL,
       SUM("B02001e2") AS WHITE,
       SUM("B02001e3") AS BLACK,
       SUM("B02001e4") AS AMERICAN_INDIAN_ALASKA_NATIVE,
       SUM("B02001e5") AS ASIAN,
       SUM("B02001e6") AS NATIVE_HAWAIIAN_PACIFIC_ISLANDER,
       SUM("B02001e7") AS OTHER_RACE,
       SUM("B02001e8") AS TWO_OR_MORE_RACES
FROM "2020_CBG_B02"
WHERE CENSUS_BLOCK_GROUP LIKE '06%'
```

Report each group as a count and a percent of the total. These are 2020 ACS five-year
estimates (2016-2020). For a county, filter on the five-character prefix instead.
