# Language spoken at home

Use for: language, spanish, speak, english, bilingual, limited english, foreign language, languages spoken at home.

`B16004` in `"2020_CBG_B16"` counts people 5 and older by age, language, and ability to speak
English. It repeats the languages for three age groups, and each language row is a subtotal of
four ability rows below it. Add the language subtotals, never the subtotal and its ability rows.

- `B16004e1` population 5 and older (the denominator)
- Speak Spanish: `B16004e4` (5 to 17) + `B16004e26` (18 to 64) + `B16004e48` (65 and over)
- Speak only English: `B16004e3` + `B16004e25` + `B16004e47`

Miami-Dade County (12086), share who speak Spanish at home:

```sql
SELECT SUM("B16004e4" + "B16004e26" + "B16004e48") AS SPANISH,
       SUM("B16004e1") AS PEOPLE_5_PLUS,
       100.0 * SUM("B16004e4" + "B16004e26" + "B16004e48") / SUM("B16004e1") AS SPANISH_PCT
FROM "2020_CBG_B16"
WHERE CENSUS_BLOCK_GROUP LIKE '12086%'
```

For other languages, call variables_in_table B16004 and use the rows it marks with INCLUDES.
Households where no one 14 and older speaks English very well are in `C16002`
(limited English speaking households).
