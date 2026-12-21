/*
Database tests: loading, consistency and constraints.
Usage: sqlite3 onpe.db < test.sql   (after schema.sql and import_data.sql)

Exactly 3 "Runtime error" messages are expected, all of them in test 5.
The tests do not leave any saved changes.
*/

.headers on
.mode column

-- SQLite does not check foreign keys by default: they must be enabled on each connection
PRAGMA foreign_keys = ON;

-- 1. Was everything loaded?
-- Expected: 172976 tally sheets (2 rounds × 86488 polling stations) and 1720766 votes
SELECT COUNT(*) AS "total_tally_sheets" FROM "tally_sheets";
SELECT COUNT(*) AS "total_votes" FROM "votes";

-- 2. Are the relationships healthy?
-- Expected: no rows
PRAGMA foreign_key_check;

-- 3. Which tally sheets have no rows in "votes"?
-- Expected: a single row, NOT INSTALLED with 505 (499 from the first round and 6 from the second).
-- Annulled tally sheets do have rows, with a count of zero.
SELECT "tally_sheet_statuses"."category", COUNT(*) AS "tally_sheets_without_votes"
FROM "tally_sheets"
JOIN "tally_sheet_statuses" ON "tally_sheet_statuses"."id" = "tally_sheets"."status_id"
WHERE "tally_sheets"."id" NOT IN (SELECT "tally_sheet_id" FROM "votes")
GROUP BY "tally_sheet_statuses"."category";

-- 4. Is the sum of votes on each tally sheet equal to its voters?
-- Expected: no rows
SELECT "tally_sheets"."id", "tally_sheets"."voters",
       SUM("votes"."vote_count") + "tally_sheets"."blank_votes" + "tally_sheets"."null_votes"
       + "tally_sheets"."challenged_votes" AS "total"
FROM "tally_sheets"
JOIN "votes" ON "votes"."tally_sheet_id" = "tally_sheets"."id"
GROUP BY "tally_sheets"."id"
HAVING "total" != "tally_sheets"."voters";

-- 5. Do the constraints work? All three INSERTs must FAIL
-- They run in a transaction with ROLLBACK: if any of them got through, it would not be saved
BEGIN TRANSACTION;

-- 5a. Negative vote
-- Expected: CHECK constraint failed: vote_count
INSERT INTO "votes" ("tally_sheet_id", "candidacy_id", "vote_count") VALUES (1, 1, -5);

-- 5b. Second tally sheet for the same polling station and round
-- Expected: UNIQUE constraint failed: tally_sheets.polling_station_id, tally_sheets.election_id
INSERT INTO "tally_sheets" ("polling_station_id", "election_id", "district_id", "status_id", "eligible_voters")
SELECT "polling_station_id", "election_id", "district_id", "status_id", "eligible_voters"
FROM "tally_sheets" WHERE "id" = 1;

-- 5c. Vote for a tally sheet that does not exist
-- Expected: FOREIGN KEY constraint failed
INSERT INTO "votes" ("tally_sheet_id", "candidacy_id", "vote_count") VALUES (999999, 1, 10);

ROLLBACK;

-- 6. Does the result match the one proclaimed by the JNE?
-- Expected: 20 rows (18 from the first round and 2 from the second) with "official" equal to "with_corrections".
-- In the second round, "file" has 410 fewer votes for Perú Libre and 387 fewer
-- for Fuerza Popular: these are the votes of the 5 tally sheets that the JNE reinstated.
SELECT * FROM "v_official_difference";
