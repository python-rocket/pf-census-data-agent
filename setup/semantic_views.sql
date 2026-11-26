-- Run this whole worksheet as ACCOUNTADMIN, after setup/snowflake_read_user.sql.
-- CENSUS_READER cannot create objects, and the Marketplace database is read-only.
-- The semantic views live in CENSUS_APP and point at the shared census tables.
--
-- If the Marketplace database name differs from the one below, replace it before running.

USE ROLE ACCOUNTADMIN;
USE WAREHOUSE COMPUTE_WH;

CREATE DATABASE IF NOT EXISTS CENSUS_APP;
CREATE SCHEMA IF NOT EXISTS CENSUS_APP.PUBLIC;

-- Full state names. The census tables only have a two-letter code in the FIPS file.
CREATE OR REPLACE TABLE CENSUS_APP.PUBLIC.STATE (
    STATE_FIPS VARCHAR(2),
    STATE_CODE VARCHAR(2),
    STATE_NAME VARCHAR
);

INSERT INTO CENSUS_APP.PUBLIC.STATE (STATE_FIPS, STATE_CODE, STATE_NAME)
VALUES
    ('01', 'AL', 'Alabama'),
    ('02', 'AK', 'Alaska'),
    ('04', 'AZ', 'Arizona'),
    ('05', 'AR', 'Arkansas'),
    ('06', 'CA', 'California'),
    ('08', 'CO', 'Colorado'),
    ('09', 'CT', 'Connecticut'),
    ('10', 'DE', 'Delaware'),
    ('11', 'DC', 'District of Columbia'),
    ('12', 'FL', 'Florida'),
    ('13', 'GA', 'Georgia'),
    ('15', 'HI', 'Hawaii'),
    ('16', 'ID', 'Idaho'),
    ('17', 'IL', 'Illinois'),
    ('18', 'IN', 'Indiana'),
    ('19', 'IA', 'Iowa'),
    ('20', 'KS', 'Kansas'),
    ('21', 'KY', 'Kentucky'),
    ('22', 'LA', 'Louisiana'),
    ('23', 'ME', 'Maine'),
    ('24', 'MD', 'Maryland'),
    ('25', 'MA', 'Massachusetts'),
    ('26', 'MI', 'Michigan'),
    ('27', 'MN', 'Minnesota'),
    ('28', 'MS', 'Mississippi'),
    ('29', 'MO', 'Missouri'),
    ('30', 'MT', 'Montana'),
    ('31', 'NE', 'Nebraska'),
    ('32', 'NV', 'Nevada'),
    ('33', 'NH', 'New Hampshire'),
    ('34', 'NJ', 'New Jersey'),
    ('35', 'NM', 'New Mexico'),
    ('36', 'NY', 'New York'),
    ('37', 'NC', 'North Carolina'),
    ('38', 'ND', 'North Dakota'),
    ('39', 'OH', 'Ohio'),
    ('40', 'OK', 'Oklahoma'),
    ('41', 'OR', 'Oregon'),
    ('42', 'PA', 'Pennsylvania'),
    ('44', 'RI', 'Rhode Island'),
    ('45', 'SC', 'South Carolina'),
    ('46', 'SD', 'South Dakota'),
    ('47', 'TN', 'Tennessee'),
    ('48', 'TX', 'Texas'),
    ('49', 'UT', 'Utah'),
    ('50', 'VT', 'Vermont'),
    ('51', 'VA', 'Virginia'),
    ('53', 'WA', 'Washington'),
    ('54', 'WV', 'West Virginia'),
    ('55', 'WI', 'Wisconsin'),
    ('56', 'WY', 'Wyoming');

-- One row per county. COUNTY_FIPS in the source is three digits; the block-group prefix is five.
CREATE OR REPLACE VIEW CENSUS_APP.PUBLIC.COUNTY AS
SELECT
    LPAD(TO_VARCHAR(STATE_FIPS), 2, '0') || LPAD(TO_VARCHAR(COUNTY_FIPS), 3, '0') AS COUNTY_FIPS,
    LPAD(TO_VARCHAR(STATE_FIPS), 2, '0') AS STATE_FIPS,
    ANY_VALUE(COUNTY) AS COUNTY_NAME,
    ANY_VALUE(STATE) AS STATE_CODE
FROM US_OPEN_CENSUS_DATA_NEIGHBORHOOD_INSIGHTS_FREE_DATASET.PUBLIC."2020_METADATA_CBG_FIPS_CODES"
GROUP BY 1, 2;

-- One row per 2020 block group. Population and the 65+ count are people.
-- Median household income stays on the row. Do not sum or average that column.
CREATE OR REPLACE VIEW CENSUS_APP.PUBLIC.BLOCK_GROUP_2020 AS
SELECT
    pop.CENSUS_BLOCK_GROUP AS CENSUS_BLOCK_GROUP,
    LEFT(pop.CENSUS_BLOCK_GROUP, 2) AS STATE_FIPS,
    LEFT(pop.CENSUS_BLOCK_GROUP, 5) AS COUNTY_FIPS,
    states.STATE_CODE AS STATE_CODE,
    states.STATE_NAME AS STATE_NAME,
    counties.COUNTY_NAME AS COUNTY_NAME,
    pop."B01001e1" AS POPULATION,
    COALESCE(pop."B01001e20", 0) + COALESCE(pop."B01001e21", 0) + COALESCE(pop."B01001e22", 0)
        + COALESCE(pop."B01001e23", 0) + COALESCE(pop."B01001e24", 0) + COALESCE(pop."B01001e25", 0)
        + COALESCE(pop."B01001e44", 0) + COALESCE(pop."B01001e45", 0) + COALESCE(pop."B01001e46", 0)
        + COALESCE(pop."B01001e47", 0) + COALESCE(pop."B01001e48", 0) + COALESCE(pop."B01001e49", 0)
        AS POPULATION_65_PLUS,
    income."B19013e1" AS MEDIAN_HOUSEHOLD_INCOME
FROM US_OPEN_CENSUS_DATA_NEIGHBORHOOD_INSIGHTS_FREE_DATASET.PUBLIC."2020_CBG_B01" AS pop
LEFT JOIN CENSUS_APP.PUBLIC.STATE AS states
    ON states.STATE_FIPS = LEFT(pop.CENSUS_BLOCK_GROUP, 2)
LEFT JOIN CENSUS_APP.PUBLIC.COUNTY AS counties
    ON counties.COUNTY_FIPS = LEFT(pop.CENSUS_BLOCK_GROUP, 5)
LEFT JOIN US_OPEN_CENSUS_DATA_NEIGHBORHOOD_INSIGHTS_FREE_DATASET.PUBLIC."2020_CBG_B19" AS income
    ON income.CENSUS_BLOCK_GROUP = pop.CENSUS_BLOCK_GROUP;

CREATE OR REPLACE VIEW CENSUS_APP.PUBLIC.BLOCK_GROUP_2019 AS
SELECT
    pop.CENSUS_BLOCK_GROUP AS CENSUS_BLOCK_GROUP,
    LEFT(pop.CENSUS_BLOCK_GROUP, 2) AS STATE_FIPS,
    LEFT(pop.CENSUS_BLOCK_GROUP, 5) AS COUNTY_FIPS,
    states.STATE_CODE AS STATE_CODE,
    states.STATE_NAME AS STATE_NAME,
    counties.COUNTY_NAME AS COUNTY_NAME,
    pop."B01001e1" AS POPULATION
FROM US_OPEN_CENSUS_DATA_NEIGHBORHOOD_INSIGHTS_FREE_DATASET.PUBLIC."2019_CBG_B01" AS pop
LEFT JOIN CENSUS_APP.PUBLIC.STATE AS states
    ON states.STATE_FIPS = LEFT(pop.CENSUS_BLOCK_GROUP, 2)
LEFT JOIN CENSUS_APP.PUBLIC.COUNTY AS counties
    ON counties.COUNTY_FIPS = LEFT(pop.CENSUS_BLOCK_GROUP, 5);

CREATE OR REPLACE SEMANTIC VIEW CENSUS_APP.PUBLIC.ACS_2020
  TABLES (
    pop AS CENSUS_APP.PUBLIC.BLOCK_GROUP_2020
      PRIMARY KEY (CENSUS_BLOCK_GROUP)
      COMMENT = '2020 ACS five-year estimates (2016-2020), one row per census block group'
  )
  FACTS (
    PRIVATE pop.population AS pop.population
      COMMENT = 'Total population estimate on one block group, B01001e1',
    PRIVATE pop.population_65_plus AS pop.population_65_plus
      COMMENT = 'People aged 65 and older on one block group',
    PUBLIC pop.median_household_income AS pop.median_household_income
      COMMENT = 'Median household income on one block group, B19013e1. Not additive. Do not sum or average across block groups.'
  )
  DIMENSIONS (
    pop.block_group AS pop.census_block_group
      COMMENT = '12-character census block group id',
    pop.state_fips AS pop.state_fips,
    pop.state_code AS pop.state_code
      WITH SYNONYMS = ('state abbreviation'),
    pop.state_name AS pop.state_name
      WITH SYNONYMS = ('state'),
    pop.county_fips AS pop.county_fips,
    pop.county_name AS pop.county_name
      WITH SYNONYMS = ('county')
  )
  METRICS (
    pop.total_population AS SUM(pop.population)
      WITH SYNONYMS = ('people', 'residents', 'population')
      COMMENT = 'People. Sum of block-group population estimates. 2020 ACS, 2016-2020.',
    pop.share_65_plus_percent AS 100.0 * SUM(pop.population_65_plus) / NULLIF(SUM(pop.population), 0)
      WITH SYNONYMS = ('percent 65 or older', 'share of people 65 or older')
      COMMENT = 'Percent of people aged 65 and older. Ratio of sums across block groups.'
  )
  COMMENT = '2020 ACS measures used by the census agent: population, share aged 65 and older, and block-group median household income.'
  AI_SQL_GENERATION 'This view is the 2020 ACS five-year estimate for 2016-2020, not the decennial census count. Use total_population for how many people live in a state or county. Filter state_name or county_name. New York State means state_name New York. District of Columbia is a state_name. share_65_plus_percent is already a percent and is a ratio of sums. median_household_income is only meaningful for one block group. Do not sum or average it, and do not report a state or county median. This view has no net worth, city, ZIP code, or census block.'
  AI_VERIFIED_QUERIES (
    california_population AS (
      QUESTION 'How many people live in California?'
      SQL 'SELECT * FROM SEMANTIC_VIEW(CENSUS_APP.PUBLIC.ACS_2020 METRICS pop.total_population WHERE pop.state_name = ''California'')'
    ),
    california_share_65_plus AS (
      QUESTION 'What share of people in California are 65 or older?'
      SQL 'SELECT * FROM SEMANTIC_VIEW(CENSUS_APP.PUBLIC.ACS_2020 METRICS pop.share_65_plus_percent WHERE pop.state_name = ''California'')'
    )
  );

CREATE OR REPLACE SEMANTIC VIEW CENSUS_APP.PUBLIC.ACS_2019
  TABLES (
    pop AS CENSUS_APP.PUBLIC.BLOCK_GROUP_2019
      PRIMARY KEY (CENSUS_BLOCK_GROUP)
      COMMENT = '2019 ACS five-year estimates (2015-2019), one row per census block group'
  )
  FACTS (
    PRIVATE pop.population AS pop.population
      COMMENT = 'Total population estimate on one block group, B01001e1'
  )
  DIMENSIONS (
    pop.block_group AS pop.census_block_group,
    pop.state_fips AS pop.state_fips,
    pop.state_code AS pop.state_code,
    pop.state_name AS pop.state_name
      WITH SYNONYMS = ('state'),
    pop.county_fips AS pop.county_fips,
    pop.county_name AS pop.county_name
      WITH SYNONYMS = ('county')
  )
  METRICS (
    pop.total_population AS SUM(pop.population)
      WITH SYNONYMS = ('people', 'residents', 'population')
      COMMENT = 'People. Sum of block-group population estimates. 2019 ACS, 2015-2019.'
  )
  COMMENT = '2019 ACS population only.'
  AI_SQL_GENERATION 'This view is the 2019 ACS five-year estimate for 2015-2019. Use it only when the question asks for 2019. Use total_population and filter state_name or county_name. The difference from the 2020 view is not a one-year change.';

GRANT USAGE ON DATABASE CENSUS_APP TO ROLE CENSUS_READER;
GRANT USAGE ON SCHEMA CENSUS_APP.PUBLIC TO ROLE CENSUS_READER;
GRANT SELECT ON TABLE CENSUS_APP.PUBLIC.STATE TO ROLE CENSUS_READER;
GRANT SELECT ON ALL VIEWS IN SCHEMA CENSUS_APP.PUBLIC TO ROLE CENSUS_READER;
GRANT SELECT ON SEMANTIC VIEW CENSUS_APP.PUBLIC.ACS_2020 TO ROLE CENSUS_READER;
GRANT SELECT ON SEMANTIC VIEW CENSUS_APP.PUBLIC.ACS_2019 TO ROLE CENSUS_READER;
GRANT REFERENCES ON SEMANTIC VIEW CENSUS_APP.PUBLIC.ACS_2020 TO ROLE CENSUS_READER;
GRANT REFERENCES ON SEMANTIC VIEW CENSUS_APP.PUBLIC.ACS_2019 TO ROLE CENSUS_READER;

-- Checks against the live tests. 2020 population:
--   California 39346023, Texas 28635442, New York 19514849,
--   Wyoming 581348, Florida 21216924, District of Columbia 701974.
--   Los Angeles County 10040682.
-- 2019 population: California 39283497.

SELECT STATE_NAME, SUM(POPULATION) AS POPULATION
FROM CENSUS_APP.PUBLIC.BLOCK_GROUP_2020
WHERE STATE_NAME IN (
    'California', 'Texas', 'New York', 'Wyoming', 'Florida', 'District of Columbia'
)
GROUP BY STATE_NAME
ORDER BY STATE_NAME;

SELECT COUNTY_NAME, SUM(POPULATION) AS POPULATION
FROM CENSUS_APP.PUBLIC.BLOCK_GROUP_2020
WHERE COUNTY_NAME = 'Los Angeles County'
GROUP BY COUNTY_NAME;

SELECT STATE_NAME, SUM(POPULATION) AS POPULATION
FROM CENSUS_APP.PUBLIC.BLOCK_GROUP_2019
WHERE STATE_NAME = 'California'
GROUP BY STATE_NAME;

SELECT *
FROM SEMANTIC_VIEW(
    CENSUS_APP.PUBLIC.ACS_2020
    METRICS pop.total_population
    WHERE pop.state_name = 'California'
);

SELECT *
FROM SEMANTIC_VIEW(
    CENSUS_APP.PUBLIC.ACS_2020
    METRICS pop.share_65_plus_percent
    WHERE pop.state_name = 'California'
);

SELECT *
FROM SEMANTIC_VIEW(
    CENSUS_APP.PUBLIC.ACS_2019
    METRICS pop.total_population
    WHERE pop.state_name = 'California'
);
