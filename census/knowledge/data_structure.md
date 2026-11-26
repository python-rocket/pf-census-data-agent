# How the Snowflake tables are laid out

Schema: `PUBLIC` in the database configured for this connection. Every name below is in that schema.

The published CSV `data/cbg_b01.csv` is not a file here. It is a wide table per release:

`"{year}_CBG_{first three characters of the variable id, uppercased}"`

| Variable `TABLE_ID` | Census table `TABLE_NUMBER` | Snowflake table |
|---|---|---|
| `B01001e1` | `B01001` | `"2020_CBG_B01"` |
| `B19001e2` | `B19001` | `"2020_CBG_B19"` |
| `B19013e1` | `B19013` | `"2020_CBG_B19"` |
| `B15003e22` | `B15003` | `"2020_CBG_B15"` |
| `B23025e5` | `B23025` | `"2020_CBG_B23"` |

Replace `2020` with `2019` for the previous ACS release. The column name is the variable id.

Snowflake uppercases unquoted identifiers. Table names start with a digit, and variable columns contain lowercase letters, so both must be double-quoted. `CENSUS_BLOCK_GROUP` is already uppercase and need not be quoted.

```sql
SELECT SUM("B01001e1") AS population_estimate
FROM "2020_CBG_B01"
WHERE CENSUS_BLOCK_GROUP LIKE '06%'
```

## Dictionary and geography tables

- `"2020_METADATA_CBG_FIELD_DESCRIPTIONS"` and `"2019_METADATA_CBG_FIELD_DESCRIPTIONS"`: `TABLE_ID` (variable), `TABLE_NUMBER`, `TABLE_TITLE`, `TABLE_TOPICS`, `TABLE_UNIVERSE`, `FIELD_LEVEL_1` through `FIELD_LEVEL_10`. `variables_in_table` reads one table number exactly. `search_variables` searches titles, topics, and field levels and returns table numbers only. `get_table_for_variable` reads one variable id.
- `"2020_METADATA_CBG_FIPS_CODES"`: `STATE`, `STATE_FIPS`, `COUNTY`, `COUNTY_FIPS`.
- `"2020_METADATA_CBG_GEOGRAPHIC_DATA"`: `CENSUS_BLOCK_GROUP`, land area, water area, latitude, longitude.
- `"2020_REDISTRICTING_CBG_DATA"` and `"2020_REDISTRICTING_METADATA_CBG_FIELD_DESCRIPTIONS"`: decennial redistricting counts. Use them only when the question asks for the 2020 census count rather than an ACS estimate. Inspect the metadata table before using a column.

`FIELD_LEVEL_1` is often the word Estimate or Margin of Error. The specific meaning is in the later field levels and in `TABLE_TITLE`.

There is no separate table per census table number. `B19001` and `B19013` share `"2020_CBG_B19"`.
