/*
Typical queries of the database users.
Usage: sqlite3 onpe.db < queries.sql

The database stores political organizations, not candidate names: each organization
ran a single presidential candidate. In the second round, Perú Libre is Pedro Castillo
and Fuerza Popular is Keiko Fujimori.

"Final votes" are the votes in the ONPE file with the JNE corrections applied.
Place names are examples: change them for the ones you need.
*/

.headers on
.mode column

-- SQLite does not check foreign keys by default: they must be enabled on each connection
PRAGMA foreign_keys = ON;

-- 1. How many votes did each candidate get in the first round, from highest to lowest?
SELECT "organization", "final_votes"
FROM "v_national_result"
WHERE "round" = 1
ORDER BY "final_votes" DESC;

-- 2. How many votes did each candidate get in the second round, from highest to lowest?
SELECT "organization", "final_votes"
FROM "v_national_result"
WHERE "round" = 2
ORDER BY "final_votes" DESC;

-- 3. What is the difference between the results of this database and the official JNE ones?
--    "file_difference" uses the original ONPE data and "final_difference", the corrected data.
--    A negative number means the database is missing votes; zero means it matches
SELECT
    "round",
    "organization",
    "official",
    "file" - "official" AS "file_difference",
    "with_corrections" - "official" AS "final_difference"
FROM "v_official_difference"
ORDER BY "round", "official" DESC;

-- 4. Which candidate won in each department or continent, and with how many votes?
--    Example: second round. For the first one, change the 2 to a 1 in step 1
--    (the id of each election matches its round).
--    If there were a tie, only one would appear; there are none in this data
WITH "department_votes" AS (
    -- Step 1: votes of each candidate in each department
    SELECT
        "departments"."name" AS "department",
        "organizations"."name" AS "organization",
        SUM("v_final_votes"."vote_count") AS "votes"
    FROM "v_final_votes"
    JOIN "tally_sheets" ON "tally_sheets"."id" = "v_final_votes"."tally_sheet_id"
    JOIN "districts" ON "districts"."id" = "tally_sheets"."district_id"
    JOIN "provinces" ON "provinces"."id" = "districts"."province_id"
    JOIN "departments" ON "departments"."id" = "provinces"."department_id"
    JOIN "candidacies" ON "candidacies"."id" = "v_final_votes"."candidacy_id"
    JOIN "organizations" ON "organizations"."id" = "candidacies"."organization_id"
    WHERE "candidacies"."election_id" = 2
    GROUP BY "departments"."id", "organizations"."id"
)
-- Step 2: the candidate with the most votes in each department.
-- In SQLite, "organization" comes from the same row that holds the MAX
SELECT "department", "organization" AS "winner", MAX("votes") AS "votes"
FROM "department_votes"
GROUP BY "department"
ORDER BY "votes" DESC;

-- 5. How many votes, and what percentage of the valid votes, did each organization get
--    in a department? Example: Cusco, first round
SELECT
    "organizations"."name" AS "organization",
    SUM("v_final_votes"."vote_count") AS "votes",
    -- SUM(SUM(...)) OVER () is the total of valid votes of all the organizations
    ROUND(100.0 * SUM("v_final_votes"."vote_count")
        / SUM(SUM("v_final_votes"."vote_count")) OVER (), 2) AS "valid_vote_percentage"
FROM "v_final_votes"
JOIN "tally_sheets" ON "tally_sheets"."id" = "v_final_votes"."tally_sheet_id"
JOIN "elections" ON "elections"."id" = "tally_sheets"."election_id"
JOIN "districts" ON "districts"."id" = "tally_sheets"."district_id"
JOIN "provinces" ON "provinces"."id" = "districts"."province_id"
JOIN "departments" ON "departments"."id" = "provinces"."department_id"
JOIN "candidacies" ON "candidacies"."id" = "v_final_votes"."candidacy_id"
JOIN "organizations" ON "organizations"."id" = "candidacies"."organization_id"
WHERE "departments"."name" = 'CUSCO'
    AND "elections"."round" = 1
GROUP BY "organizations"."id"
ORDER BY "votes" DESC;

-- 6. What were the turnout and the absenteeism in each department or continent?
--    Example: second round. Voters of polling stations not installed count as absent
SELECT
    "departments"."name" AS "department",
    "departments"."scope",
    SUM("tally_sheets"."eligible_voters") AS "eligible_voters",
    SUM(COALESCE("corrections"."voters", "tally_sheets"."voters")) AS "voters",
    ROUND(100.0 * SUM(COALESCE("corrections"."voters", "tally_sheets"."voters"))
        / SUM("tally_sheets"."eligible_voters"), 2) AS "turnout",
    ROUND(100.0 - 100.0 * SUM(COALESCE("corrections"."voters", "tally_sheets"."voters"))
        / SUM("tally_sheets"."eligible_voters"), 2) AS "absenteeism"
FROM "tally_sheets"
JOIN "elections" ON "elections"."id" = "tally_sheets"."election_id"
JOIN "districts" ON "districts"."id" = "tally_sheets"."district_id"
JOIN "provinces" ON "provinces"."id" = "districts"."province_id"
JOIN "departments" ON "departments"."id" = "provinces"."department_id"
LEFT JOIN "corrections" ON "corrections"."tally_sheet_id" = "tally_sheets"."id"
WHERE "elections"."round" = 2
GROUP BY "departments"."id"
ORDER BY "turnout" DESC;

-- 7. How many tally sheets are there in each status, by round? According to the original ONPE file
SELECT
    "elections"."round",
    "tally_sheet_statuses"."category",
    COUNT(*) AS "tally_sheets"
FROM "tally_sheets"
JOIN "elections" ON "elections"."id" = "tally_sheets"."election_id"
JOIN "tally_sheet_statuses" ON "tally_sheet_statuses"."id" = "tally_sheets"."status_id"
GROUP BY "elections"."round", "tally_sheet_statuses"."category"
ORDER BY "elections"."round", "tally_sheets" DESC;

-- 8. Which tally sheets explain the difference between the file and the official result?
SELECT
    "polling_stations"."number" AS "polling_station",
    "districts"."name" AS "district",
    "corrections"."resolution",
    "organizations"."name" AS "organization",
    "votes"."vote_count" AS "file_votes",
    "corrected_votes"."vote_count" AS "corrected_votes"
FROM "corrections"
JOIN "tally_sheets" ON "tally_sheets"."id" = "corrections"."tally_sheet_id"
JOIN "polling_stations" ON "polling_stations"."id" = "tally_sheets"."polling_station_id"
JOIN "districts" ON "districts"."id" = "tally_sheets"."district_id"
JOIN "corrected_votes" ON "corrected_votes"."correction_id" = "corrections"."id"
JOIN "votes"
    ON "votes"."tally_sheet_id" = "tally_sheets"."id"
    AND "votes"."candidacy_id" = "corrected_votes"."candidacy_id"
JOIN "candidacies" ON "candidacies"."id" = "corrected_votes"."candidacy_id"
JOIN "organizations" ON "organizations"."id" = "candidacies"."organization_id"
ORDER BY "polling_stations"."number", "organizations"."name";

-- 9. In which districts did the winner change between the first and the second round?
--    A district with a tie in either round has no single winner, so it is left out
--    (there are 15 ties, all of them in districts or cities with few votes)
WITH "district_votes" AS (
    -- Step 1: votes of each organization in each district and round
    SELECT
        "tally_sheets"."district_id",
        "tally_sheets"."election_id",
        "candidacies"."organization_id",
        SUM("v_final_votes"."vote_count") AS "votes"
    FROM "v_final_votes"
    JOIN "tally_sheets" ON "tally_sheets"."id" = "v_final_votes"."tally_sheet_id"
    JOIN "candidacies" ON "candidacies"."id" = "v_final_votes"."candidacy_id"
    GROUP BY "tally_sheets"."district_id", "tally_sheets"."election_id", "candidacies"."organization_id"
),
"district_ranking" AS (
    -- Step 2: position of each organization, and how many organizations got the same votes
    SELECT
        "district_id", "election_id", "organization_id",
        RANK() OVER (PARTITION BY "district_id", "election_id" ORDER BY "votes" DESC) AS "position",
        COUNT(*) OVER (PARTITION BY "district_id", "election_id", "votes") AS "same_votes"
    FROM "district_votes"
),
"district_winners" AS (
    -- Step 3: only the first place without a tie
    SELECT "district_id", "election_id", "organization_id"
    FROM "district_ranking"
    WHERE "position" = 1 AND "same_votes" = 1
)
-- Step 4: compare the winner of each round
SELECT
    "departments"."name" AS "department",
    "districts"."name" AS "district",
    "first_organization"."name" AS "first_round_winner",
    "second_organization"."name" AS "second_round_winner"
FROM "district_winners" AS "first"
JOIN "district_winners" AS "second"
    ON "second"."district_id" = "first"."district_id"
    AND "second"."election_id" = 2
JOIN "organizations" AS "first_organization" ON "first_organization"."id" = "first"."organization_id"
JOIN "organizations" AS "second_organization" ON "second_organization"."id" = "second"."organization_id"
JOIN "districts" ON "districts"."id" = "first"."district_id"
JOIN "provinces" ON "provinces"."id" = "districts"."province_id"
JOIN "departments" ON "departments"."id" = "provinces"."department_id"
WHERE "first"."election_id" = 1
    AND "first"."organization_id" != "second"."organization_id"
ORDER BY "departments"."name", "districts"."name";

-- 10. Record a JNE correction without changing the original votes.
--     Example with made-up figures: polling station 900113, annulled in the second round.
--     It runs in a transaction with ROLLBACK so that the example is not saved;
--     to record a real correction, change ROLLBACK to COMMIT
BEGIN TRANSACTION;

-- Step 1: the correction, with the final voters, blank votes and null votes
INSERT INTO "corrections" ("tally_sheet_id", "resolution", "final_status_id", "voters", "blank_votes", "null_votes")
SELECT
    "tally_sheets"."id",
    '0000-2021-JNE',
    (SELECT "id" FROM "tally_sheet_statuses" WHERE "description" = 'COUNTED AFTER RESOLUTION'),
    78, 2, 6
FROM "tally_sheets"
JOIN "polling_stations" ON "polling_stations"."id" = "tally_sheets"."polling_station_id"
JOIN "elections" ON "elections"."id" = "tally_sheets"."election_id"
WHERE "polling_stations"."number" = '900113'
    AND "elections"."round" = 2;

-- Step 2: the final votes of each candidacy
INSERT INTO "corrected_votes" ("correction_id", "candidacy_id", "vote_count")
SELECT "corrections"."id", "candidacies"."id", "new_votes"."vote_count"
FROM (
    SELECT 'PARTIDO POLITICO NACIONAL PERU LIBRE' AS "organization", 40 AS "vote_count"
    UNION ALL
    SELECT 'FUERZA POPULAR', 30
) AS "new_votes"
JOIN "organizations" ON "organizations"."name" = "new_votes"."organization"
JOIN "candidacies"
    ON "candidacies"."organization_id" = "organizations"."id"
    AND "candidacies"."election_id" = (SELECT "id" FROM "elections" WHERE "round" = 2)
JOIN "corrections" ON "corrections"."resolution" = '0000-2021-JNE';

-- Step 3: check it. The file still has 0 votes and the final votes are the corrected ones
SELECT "v_final_votes"."candidacy_id", "votes"."vote_count" AS "file_votes", "v_final_votes"."vote_count" AS "final_votes"
FROM "v_final_votes"
JOIN "votes"
    ON "votes"."tally_sheet_id" = "v_final_votes"."tally_sheet_id"
    AND "votes"."candidacy_id" = "v_final_votes"."candidacy_id"
JOIN "corrections" ON "corrections"."tally_sheet_id" = "v_final_votes"."tally_sheet_id"
WHERE "corrections"."resolution" = '0000-2021-JNE';

ROLLBACK;
