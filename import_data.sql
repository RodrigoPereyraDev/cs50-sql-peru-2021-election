/*
Imports the CSVs in order: parent tables first, child tables afterwards.
Usage: sqlite3 onpe.db < import_data.sql   (after applying schema.sql)
*/

PRAGMA foreign_keys = ON;

-- Location
.import --csv --skip 1 ./csv/departments.csv departments
.import --csv --skip 1 ./csv/provinces.csv provinces
.import --csv --skip 1 ./csv/districts.csv districts
.import --csv --skip 1 ./csv/polling_stations.csv polling_stations

-- Catalogs
.import --csv --skip 1 ./csv/elections.csv elections
.import --csv --skip 1 ./csv/organizations.csv organizations
.import --csv --skip 1 ./csv/candidacies.csv candidacies
.import --csv --skip 1 ./csv/tally_sheet_statuses.csv tally_sheet_statuses
.import --csv --skip 1 ./csv/observation_types.csv observation_types

-- Facts
-- .import leaves empty cells as '' and not as NULL, and the constraints would
-- reject those rows. That is why the tables with empty cells first go through a
-- temporary table without constraints and are then copied with NULLIF.
CREATE TEMP TABLE "tmp_tally_sheets" (
    "id", "polling_station_id", "election_id", "district_id", "status_id",
    "observation_code", "eligible_voters", "voters",
    "blank_votes", "null_votes", "challenged_votes"
);
.import --csv --skip 1 --schema temp ./csv/tally_sheets.csv tmp_tally_sheets
INSERT INTO "tally_sheets" (
    "id", "polling_station_id", "election_id", "district_id", "status_id",
    "observation_code", "eligible_voters", "voters",
    "blank_votes", "null_votes", "challenged_votes"
)
SELECT
    "id", "polling_station_id", "election_id", "district_id", "status_id",
    NULLIF("observation_code", ''), "eligible_voters", NULLIF("voters", ''),
    "blank_votes", "null_votes", "challenged_votes"
FROM "tmp_tally_sheets";
DROP TABLE "tmp_tally_sheets";

.import --csv --skip 1 ./csv/votes.csv votes

CREATE TEMP TABLE "tmp_official_results" (
    "id", "election_id", "concept", "candidacy_id", "votes", "source"
);
.import --csv --skip 1 --schema temp ./csv/official_results.csv tmp_official_results
INSERT INTO "official_results" ("id", "election_id", "concept", "candidacy_id", "votes", "source")
SELECT "id", "election_id", "concept", NULLIF("candidacy_id", ''), "votes", "source"
FROM "tmp_official_results";
DROP TABLE "tmp_official_results";

-- JNE corrections
.import --csv --skip 1 ./csv/corrections.csv corrections
.import --csv --skip 1 ./csv/corrected_votes.csv corrected_votes

-- Check: it must not return any rows
PRAGMA foreign_key_check;
