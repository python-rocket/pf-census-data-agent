# Housing units for a state or county

Use for: housing units, homes, dwellings, vacant, occupied, owner, renter, tenure.

Housing is census table `B25001` (housing units), stored in `"2020_CBG_B25"`. The count is
housing units, not people and not households.

- `B25001e1` total housing units

Sum it across the block groups of the place.

Texas is state FIPS 48. Block groups in Texas start with `48`.

```sql
SELECT SUM("B25001e1") AS HOUSING_UNITS
FROM "2020_CBG_B25"
WHERE CENSUS_BLOCK_GROUP LIKE '48%'
```

Confirm the variable meaning with get_table_for_variable if unsure. Report the figure as
housing units, a 2020 ACS five-year estimate (2016-2020). For a county, filter on the
five-character prefix instead.
