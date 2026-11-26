# SafeGraph US Open Census Data — Data Reference for an Analytical Agent

> **Scope of this reference:** This document summarizes the data structure, terminology, CSV naming conventions, and worked retrieval examples discussed in our conversation. It describes the *published SafeGraph CSV model*, not the actual names of objects in a Snowflake account. No new external research or schema inspection was performed for this document. Example data values are illustrative, not results from executing queries.

## 1. What the data represents

SafeGraph's US Open Census dataset contains **aggregated statistics about people, households, and housing in US geographic areas**. It is **not** a database of individual people or individual household records.

Topics discussed include:

- **Population and demographics:** population totals, sex, age groups, race and ethnicity.
- **Income and poverty:** household income distributions, median household income, poverty.
- **Education:** levels of educational attainment and school enrollment.
- **Employment:** labor-force status, occupations, industries.
- **Housing:** housing units, households, ownership/rental and housing characteristics.
- **Household/family characteristics:** household size and family composition.
- **Other survey attributes:** language, citizenship and commuting characteristics.

The published package was described as containing **thousands of variables** (more than 7,500 attributes per ACS release). A variable is one defined statistical measurement for a geographic area.

## 2. Surveys, releases, and time

### American Community Survey (ACS)

The **ACS** is a Census Bureau household survey. Its published data are statistical **estimates**, not individual responses and not necessarily exact population counts. The discussed SafeGraph package includes these **five-year ACS releases**:

| Release label | Survey reference period |
|---|---|
| 2016 ACS | 2012–2016 |
| 2017 ACS | 2013–2017 |
| 2018 ACS | 2014–2018 |
| 2019 ACS | 2015–2019 |
| 2020 ACS | 2016–2020 |

**Crucial:** “2020 ACS” means an estimate based on the **2016–2020 five-year period**, not a measurement taken only in calendar year 2020. Adjacent releases use **overlapping periods**. A comparison between them must not be presented as a precise year-over-year change.

### 2020 Decennial Census

The package was also described as including **2020 Decennial Census Redistricting Data**, a separate set of population and housing counts/demographic categories with a different organization (discussed as `cbg_data.csv`). It is not interchangeable with the richer ACS socioeconomic variables.

### Working assumption

If the surrounding application chooses to use only the **newest ACS release in this discussed package**, that is **2020 ACS**. Preserve the release and reference-period label in results. Do not silently mix ACS years or mix ACS with Decennial Census data.

## 3. Geographic entity: Census Block Group (CBG)

The principal geographic unit discussed for the ACS CSV data is a **Census Block Group**, abbreviated **CBG**, not an individual Census Block.

Geographic hierarchy:

`United States → State → County → Census Tract → Census Block Group → Census Block`

A CBG is a small geographic area comprising several Census Blocks; it was described as generally corresponding to roughly **600–3,000 people**.

Each CBG has a **12-digit identifier**, typically represented in the data as the `census_block_group` field:

| Segment | Length | Example from `060014001001` |
|---|---:|---|
| State FIPS | 2 digits | `06` |
| County FIPS | 3 digits | `001` |
| Census tract | 6 digits | `400100` |
| Block group | 1 digit | `1` |

Examples of useful geographic prefixes mentioned in the conversation:

- California: state prefix `06`.
- Texas: state prefix `48`.
- Los Angeles County, California: state + county prefix `06037`.

**Important:** Treat geographic identifiers as **strings** so that leading zeroes are preserved. A state or county can consist of many CBGs. For a state/county-level question, the relevant geographic set is the CBGs belonging to it, not one arbitrary CBG. Geographic entities such as cities and ZIP codes may **not align cleanly** with CBG boundaries; do not assume they are equivalent to simple state/county-prefix filters.

The metadata file discussed for geographic lookup is:

- `metadata/cbg_fips_codes.csv` — reference information connecting geographic identifiers/names/codes. We discussed fields such as `state`, `state_fips`, `county`, and `county_fips`; check their actual presence and form in the data being read.

## 4. The metadata hierarchy — four different concepts

Keep these concepts distinct:

**Topic → Census table → Variable → Value for one CBG/release**

Example:

`Income → B19001 (Household Income Distribution) → B19001e2 (households earning <$10,000) → 25 (illustrative CBG value)`

### Topic

A **broad conceptual category**, for example `Income`, `Education`, or `Age and Sex`. It is **not** itself a numerical column in the statistical data.

### Census table (`table_number`)

A **logical set of related statistical variables**, not necessarily a physical SQL table or separate CSV.

Examples:

- `B19001`: Household Income Distribution.
- `B19013`: Median Household Income.
- `B01001`: Sex by Age.

`B19001` and `B19013` are different *Census tables*, but their data variables can live in the **same physical CSV** (`cbg_b19.csv`). In `B19013`, the `013` identifies a particular statistical table; it is not a mathematical operation.

### Variable (`table_id` in the discussed field-description metadata)

A **particular statistical measurement** and, in the SafeGraph wide CSV layout, an **actual data column**.

Examples:

- `B19001e1`: total households, within the household income distribution table.
- `B19001e2`: households earning less than $10,000.
- `B19013e1`: median household income.
- `B01001e1`: total population estimate.

The `e` in these IDs denotes an **estimate**, and the trailing number denotes the specific field within its Census table. We also discussed `B19013m1` as a corresponding margin-of-error column. Do not mistake estimates for margins of error.

### Value

A numerical value at the **intersection of variable + CBG + survey release**. For example:

| Release | CBG | Variable | Illustrative value | Meaning |
|---|---|---|---:|---|
| 2020 ACS | `060014001001` | `B19001e2` | 25 | Estimated households earning less than $10,000 in that CBG |

A single variable column contains different values across CBG rows.

## 5. Metadata file: `metadata/cbg_field_descriptions.csv`

This file is the **data dictionary** for the Census variables. It helps identify **what a variable means** before accessing its numerical values.

Fields discussed for the 2017–2020 metadata layout:

| Field | Role |
|---|---|
| `table_topics` | Broad category, e.g. Income |
| `table_number` | Census table identifier, e.g. `B19001` |
| `table_title` | Human-readable title, e.g. Household Income Distribution |
| `table_id` | Specific field/variable identifier, e.g. `B19001e2` |
| `table_universe` | Population or households to which the statistical measurement applies |
| `field_level_1` … `field_level_10` | Hierarchical descriptions further specifying the measurement |

**Note:** We discussed that the **2016 metadata format differs**; do not assume identical metadata columns across every release.

Illustrative simplified rows:

| table_topics | table_number | table_title | table_id | Specific meaning |
|---|---|---|---|---|
| Income | B19001 | Household Income Distribution | `B19001e1` | Total households |
| Income | B19001 | Household Income Distribution | `B19001e2` | Households earning less than $10,000 |
| Income | B19001 | Household Income Distribution | `B19001e3` | Households earning $10,000–$14,999 |
| Income | B19013 | Median Household Income | `B19013e1` | Median household income |
| Age and Sex | B01001 | Sex By Age | `B01001e1` | Total population |

These are explanatory selections, not a full metadata dump. The metadata identifies the variable **and its meaning**, but it does **not necessarily encode whether that variable can safely be summed, averaged, or otherwise aggregated**.

## 6. How the CSV filename is determined

The published SafeGraph ACS CSV convention discussed in the chat is:

`data/cbg_<first 3 characters of variable ID, lowercased>.csv`

Examples:

| Variable / field (`table_id`) | Census table (`table_number`) | Physical data CSV |
|---|---|---|
| `B01001e1` | `B01001` | `data/cbg_b01.csv` |
| `B01001e20` | `B01001` | `data/cbg_b01.csv` |
| `B15003e22` | `B15003` | `data/cbg_b15.csv` |
| `B19001e2` | `B19001` | `data/cbg_b19.csv` |
| `B19013e1` | `B19013` | `data/cbg_b19.csv` |
| `B23025e5` | `B23025` | `data/cbg_b23.csv` |

Examples of topic families discussed:

| CSV | Broad content |
|---|---|
| `cbg_b01.csv` | Population, age, sex |
| `cbg_b02.csv` | Race |
| `cbg_b11.csv` | Households and families |
| `cbg_b15.csv` | Education |
| `cbg_b19.csv` | Household income |
| `cbg_b23.csv` | Employment |
| `cbg_b25.csv` | Housing |

**Translation for an SQL/data engineer:** The **CSV** corresponds to a physical wide data table, a **Census table number** (`B19001`) is a logical group of columns inside it, and a **variable** (`B19001e2`) corresponds to one actual statistical column. `table_id` provides both the **file prefix** and the **exact column name**.

## 7. Two independent discovery paths

Most questions need two lookups, and sometimes a third decision about the calculation:

### A. WHAT — variable discovery

1. Identify the topic/concept (e.g. income).
2. Examine `cbg_field_descriptions.csv` for relevant Census tables (`table_number`, `table_title`).
3. Inspect variable descriptions and the `table_universe` to identify one or more exact `table_id` values.
4. Use each `table_id` to determine the relevant CSV and column(s).

Variable discovery can be **progressive**: topic → Census tables → variables; or **direct**: search the metadata descriptions for a concept. Do not equate a broad topic with a single column.

### B. WHERE — geography discovery

1. Identify the intended geography: an individual CBG, a county, state, etc.
2. Resolve its geographic code or the appropriate set of CBG IDs.
3. Use the CBG ID or prefix to select the geographic rows.
4. If the geography cannot be resolved unambiguously, preserve that ambiguity rather than assuming an arbitrary region.

### C. HOW — calculation

The variable(s) and CBG(s) identify the raw inputs; the **requested calculation** defines the answer. A question may ask for a single value, sum across regions, ratio, comparison, ranking, or distribution.

**General principle:** `Variable(s) + CBG(s) + Release + Valid operation → Answer`

## 8. Worked retrieval examples

The examples below describe **logical retrieval and calculation** based on the discussed CSV fields, without imposing a particular SQL tool API or Snowflake object naming convention.

### Example 1 — Total population in California

**Question:** “How many people live in California?” (using 2020 ACS)

- **WHAT:** In `metadata/cbg_field_descriptions.csv`, identify `B01001e1` = total population estimate, Census table `B01001` (Sex By Age).
- **FILE/COLUMN:** `data/cbg_b01.csv` → `B01001e1`.
- **WHERE:** California state FIPS prefix `06`; select `census_block_group` values beginning with `06`.
- **HOW:** Sum `B01001e1` for the selected CBGs.
- **REPORT:** California population **estimate for the 2016–2020 ACS period**, not an exact 2020 census-day count.

### Example 2 — Households in California earning less than $10,000

**Question:** “How many households in California earn less than $10,000?”

- **WHAT:** Topic Income → Census table `B19001` (Household Income Distribution) → variable `B19001e2` (households earning less than $10,000).
- **FILE/COLUMN:** `data/cbg_b19.csv` → `B19001e2`.
- **WHERE:** CBG IDs beginning with `06`.
- **HOW:** Sum `B19001e2` across those CBGs.
- **REPORT:** Estimate of number of **households**, not people; include the ACS period.

Related variables in this table include `B19001e1` (total households) and `B19001e3` (households earning $10,000–$14,999).

### Example 3 — Percentage of Texas residents aged 65+

**Question:** “What percentage of people in Texas are 65 or older?”

- **WHAT:** Census table `B01001` (Sex By Age).
- **NUMERATOR:** `B01001e20` through `B01001e25` (male age-65+ groups) and `B01001e44` through `B01001e49` (female age-65+ groups).
- **DENOMINATOR:** `B01001e1` (total population).
- **FILE:** All those fields are in `data/cbg_b01.csv`.
- **WHERE:** Texas prefix `48`.
- **HOW:** `100 × SUM(all relevant 65+ counts across Texas CBGs) / SUM(total population across the same CBGs)`.
- **DO NOT:** Average the individual CBG age-65+ percentages without considering population size.

### Example 4 — Percentage of California residents aged 25+ with bachelor's degree or higher

**Question:** “What percentage of adults in California have at least a bachelor's degree?”

- **WHAT:** Education → Census table `B15003` (Educational Attainment for population aged 25+).
- **NUMERATOR:** `B15003e22` (bachelor's), `B15003e23` (master's), `B15003e24` (professional), `B15003e25` (doctorate).
- **DENOMINATOR:** `B15003e1` (population aged 25+).
- **FILE:** `data/cbg_b15.csv`.
- **WHERE:** California prefix `06`.
- **HOW:** Sum the degree-category counts across California CBGs and divide by the sum of the age-25+ population counts; multiply by 100.
- **REPORT:** Explain that the Census measure covers **ages 25+**, not every adult aged 18+.

### Example 5 — Highest-median-income CBGs in Los Angeles County

**Question:** “Which neighborhoods in Los Angeles County have the highest median household income?”

- **WHAT:** Income → Census table `B19013` → `B19013e1` (median household income estimate); `B19013m1` was discussed as its margin of error.
- **FILE:** `data/cbg_b19.csv`.
- **WHERE:** Los Angeles County's state/county prefix `06037`.
- **HOW:** Find the matching CBG rows, exclude missing/invalid income estimates, and **rank individual CBGs** by `B19013e1`.
- **REPORT:** The ranked results are **Census Block Groups**; they may not coincide with neighborhoods as commonly named.
- **DO NOT:** Average the CBG median values to claim an overall county median.

### Example 6 — Unemployed people in Texas

**Question:** “How many people are unemployed in Texas?”

- **WHAT:** Employment Status → Census table `B23025` → `B23025e5` (unemployed people in the civilian labor force).
- **FILE:** `data/cbg_b23.csv`.
- **WHERE:** Texas prefix `48`.
- **HOW:** Sum `B23025e5` across matching CBGs.
- **REPORT:** Use the Census definition of unemployment, not a casual interpretation of “people without jobs.”

### Example 7 — Comparing releases for a single CBG

**Question:** “How did the population estimate for CBG `060014001001` change between the 2018 and 2020 ACS releases?”

- **WHAT:** `B01001e1`, total population estimate.
- **WHERE:** Same CBG, `060014001001`, subject to verifying geographic compatibility.
- **WHEN:** Read that variable from the **2018 ACS** release and from the **2020 ACS** release.
- **HOW:** Compare the two estimates.
- **REPORT:** These represent **overlapping five-year windows** (2014–2018 versus 2016–2020); the difference is **not** an exact year-to-year population change.

## 9. Statistical meaning and limitations

A syntactically valid query can still give a statistically misleading answer. Preserve these distinctions:

- **Counts** (such as population or number of households): Can generally be summed across compatible, non-overlapping geographic units, using the same release and universe.
- **Percentages:** For a larger region, usually compute a **ratio of aggregated numerators and denominators**; do **not** simply average CBG percentages.
- **Medians:** **Non-additive.** Do not sum or average CBG medians to derive a state or county median. Use an appropriate official aggregate if available; otherwise state the limitation.
- **Universes:** Check whether a variable counts **people, households, housing units, employed civilians, or an age-restricted subset**. Different universes cannot be freely mixed as numerator and denominator.
- **Estimates and margins of error:** ACS variables can represent estimates and may have uncertainty. Do not treat them as exact counts without qualification. Do not casually add margins of error as if they were counts.
- **Time:** Do not describe five-year ACS estimates as single-year measurements. Neighboring releases overlap; comparing them requires caution.
- **Geographies:** Some geographic regions cannot be represented by a simple CBG prefix; arbitrary ZIP/city/neighborhood mapping may require additional spatial or reference information.
- **Data availability:** A topic such as “Income” does not imply that every related concept (such as wealth or net worth) is present. A question can be reasonable but unsupported by the dataset.
- **Missing or invalid values:** Check for unavailable or invalid values before aggregating; exact encoding needs to be confirmed in the data itself.

## 10. Terminology quick reference

| Term | Meaning here | Analogy for a PostgreSQL engineer |
|---|---|---|
| `table_topics` | Broad category, e.g. Income | Metadata category/tag |
| `table_number` | Logical Census table, e.g. `B19001` | Group of related columns, **not** necessarily a physical table |
| `table_id` | Exact Census variable, e.g. `B19001e2` | Physical statistical column identifier |
| `cbg_b19.csv` | Physical CSV holding B19-family columns | Physical wide SQL table |
| `census_block_group` | Geographic row identifier | Geographic key |
| ACS release | Estimate publication/reference window | Dataset version/period |
| `e` / `m` suffix | Estimate / margin of error | Statistical measurement kind |

## 11. Minimal logical recipe for a new question

1. **Interpret the requested concept:** What is being measured, and which population/household universe does it refer to?
2. **Identify variable(s):** Use the field-description metadata to find exact variable IDs and their meaning.
3. **Identify geography:** Resolve the intended CBG or set of CBGs from the geographical reference.
4. **Select a compatible release:** Under the simplified assumption, use 2020 ACS; do not mix unrelated surveys implicitly.
5. **Determine a valid calculation:** Direct value, sum of counts, ratio of sums, ranking, comparison, etc.
6. **Retrieve the required numerical fields:** Use the variable IDs (and corresponding CSV family) for the selected CBG rows.
7. **Interpret the result correctly:** State measure, geography, unit, reference period, and relevant limitations; report uncertainty or inability to answer when necessary.

**In one sentence:** The metadata tells you **what each column means**, the CBG key tells you **where a value applies**, the ACS release tells you **when the estimate applies**, and the statistical operation tells you **how to turn the retrieved data into an answer**.
