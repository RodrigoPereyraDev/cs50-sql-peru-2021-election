PRAGMA foreign_keys = ON;
-- ///////// GEOGRAPHY MAPPING //////////
--The following tables are like a Matryoshka doll (hehe)
CREATE TABLE "departments" (
    "id" INTEGER,
    "code" TEXT NOT NULL UNIQUE CHECK (length("code") = 2), --similar to the states in the USA
    "name" TEXT NOT NULL,
    "scope" TEXT NOT NULL CHECK ("scope" IN ('PERU', 'ABROAD')),
    PRIMARY KEY ("id")
);
--"departments" contains "provinces"
CREATE TABLE "provinces" (
    "id" INTEGER,
    "department_id" INTEGER NOT NULL,
    "code" TEXT NOT NULL UNIQUE CHECK (length("code") = 4),
    "name" TEXT NOT NULL,
    PRIMARY KEY ("id"),
    FOREIGN KEY ("department_id") REFERENCES "departments"("id")
);
--"provinces" contains "districts"
CREATE TABLE "districts" (
    "id" INTEGER,
    "province_id" INTEGER NOT NULL,
    "location_code" TEXT NOT NULL UNIQUE CHECK (length("location_code") = 6), --this official code is called "ubigeo" in Peru
    "name" TEXT NOT NULL,
    PRIMARY KEY ("id"),
    FOREIGN KEY ("province_id") REFERENCES "provinces"("id")
);

-- ////// CANDIDACY //////
--That year, there were only two phases: 1st, a general one with several candidates; 2nd, a runoff between the two with the most votes.
CREATE TABLE "elections" (
    "id" INTEGER,
    "round" INTEGER NOT NULL UNIQUE CHECK ("round" IN (1, 2)),
    "name" TEXT NOT NULL UNIQUE,
    "date" TEXT NOT NULL, --- ISO convention taught in the course: (YYYY-MM-DD)
    PRIMARY KEY ("id")
);

CREATE TABLE "organizations" (
    "id" INTEGER,
    "name" TEXT NOT NULL UNIQUE,
    PRIMARY KEY ("id")
);

--Each row of "candidacies" represents the participation of one organization in one round.
--It is separate from "organizations" because the same organization appears in a different source column in each round

CREATE TABLE "candidacies" (
    "id" INTEGER,
    "election_id" INTEGER NOT NULL,
    "organization_id" INTEGER NOT NULL,
    "source_column" TEXT NOT NULL, -- This is how the candidate is referred to in each phase:
    --For example, VOTOS_P1 matched Partido Nacionalista Peruano in the first phase, while it matched Perú Libre in the second phase.
    UNIQUE ("election_id", "organization_id"), --- Each organization appears only once in an election. Two candidates of the same organization can not participate at the same time.
    UNIQUE ("election_id", "source_column"), ---- In each election, a source column belongs to only one organization.
    PRIMARY KEY ("id"),
    FOREIGN KEY ("election_id") REFERENCES "elections"("id"),
    FOREIGN KEY ("organization_id") REFERENCES "organizations"("id")
);

--A "polling station" is a way to organize a group of people who vote in the same place.
CREATE TABLE "polling_stations" (
    "id" INTEGER ,
    "number" TEXT NOT NULL UNIQUE CHECK (length("number") = 6),
    PRIMARY KEY ("id")
);
--In each round, a "polling station" submits one "tally sheet" (one and only one).

CREATE TABLE "tally_sheets" (
    "id" INTEGER ,
    "polling_station_id" INTEGER NOT NULL,
    "election_id" INTEGER NOT NULL,
    "district_id" INTEGER NOT NULL,
    "status_id" INTEGER NOT NULL,
    "observation_code" TEXT,
    "eligible_voters" INTEGER NOT NULL CHECK ("eligible_voters" > 0),
    "voters" INTEGER CHECK ("voters" >= 0 AND "voters" <= "eligible_voters"),
    "blank_votes" INTEGER NOT NULL DEFAULT 0 CHECK ("blank_votes" >= 0),
    "null_votes" INTEGER NOT NULL DEFAULT 0 CHECK ("null_votes" >= 0),
    "challenged_votes" INTEGER NOT NULL DEFAULT 0 CHECK ("challenged_votes" >= 0),
    UNIQUE ("polling_station_id", "election_id"), -- Only one tally sheet per polling station in each round
    PRIMARY KEY ("id"),
    FOREIGN KEY ("polling_station_id") REFERENCES "polling_stations"("id"), --A "polling station" represents the group of people designated to vote in the same room, and those votes are registered in a "tally sheet"
    FOREIGN KEY ("election_id") REFERENCES "elections"("id"), --A tally sheet can contain votes from either phase (1st or 2nd)
    FOREIGN KEY ("district_id") REFERENCES "districts"("id"), --This tally sheet is in a "district".
    FOREIGN KEY ("status_id") REFERENCES "tally_sheet_statuses"("id"), --A tally sheet can have different statuses assigned by ONPE and JNE (gov institutions)
    FOREIGN KEY ("observation_code") REFERENCES "observation_types"("code") --This registers the evaluation of ONPE and JNE with a code
);

CREATE TABLE "tally_sheet_statuses" (
    "id" INTEGER,
    "description" TEXT NOT NULL UNIQUE,
    "category" TEXT NOT NULL CHECK ("category" IN ('COUNTED', 'RESOLVED', 'ANNULLED', 'NOT INSTALLED', 'IN PROCESS')),
    PRIMARY KEY ("id")
);

CREATE TABLE "observation_types" (
    "code" TEXT CHECK (length("code") = 1),
    "description" TEXT NOT NULL,
    PRIMARY KEY ("code")
);

CREATE TABLE "votes" (
    "tally_sheet_id" INTEGER NOT NULL,
    "candidacy_id" INTEGER NOT NULL ,
    "vote_count" INTEGER NOT NULL CHECK ("vote_count" >= 0),
    PRIMARY KEY ("tally_sheet_id", "candidacy_id"),
    FOREIGN KEY ("tally_sheet_id") REFERENCES "tally_sheets"("id"),
    FOREIGN KEY ("candidacy_id") REFERENCES "candidacies"("id")
);

--OFFICIAL RESULTS TABLE, which is used to compare.
CREATE TABLE "official_results" (
    "id" INTEGER,
    "election_id" INTEGER NOT NULL,
    "concept" TEXT NOT NULL CHECK ("concept" IN ('CANDIDACY', 'BLANK VOTES', 'NULL VOTES', 'VOTES CAST')),
    "candidacy_id" INTEGER,
    "votes" INTEGER NOT NULL CHECK ("votes" >= 0),
    "source" TEXT NOT NULL,
    PRIMARY KEY ("id"),
    FOREIGN KEY ("election_id") REFERENCES "elections"("id"),
    FOREIGN KEY ("candidacy_id") REFERENCES "candidacies"("id"),
    CHECK (("concept" = 'CANDIDACY') = ("candidacy_id" IS NOT NULL))
);

--The following tables were created because, in a first version, there was a difference between my results and the official ones:
--The reason was that the open access database had some ANNULLED tally sheets. However, 5 of those tally sheets were later appealed by the organizations in dispute.
--I've already mentioned this in generate_csv.py. In fact, I realized it because I remembered all the controversy around the vote counting.
--I don't know how it is in other countries, but for as long as I can remember, every election here has had these discussions and appeals.

-- I decided to make these corrections with these tables rather than changing the raw data because I want to maintain the original source
--and because this schema can be used in future elections and be updated while the vote counting is under way.

CREATE TABLE "corrections" (
    "id" INTEGER,
    "tally_sheet_id" INTEGER NOT NULL UNIQUE ,
    "resolution" TEXT NOT NULL,
    "final_status_id" INTEGER NOT NULL,
    "voters" INTEGER NOT NULL CHECK ("voters" >= 0),
    "blank_votes" INTEGER NOT NULL CHECK ("blank_votes" >= 0),
    "null_votes" INTEGER NOT NULL CHECK ("null_votes" >= 0),
    PRIMARY KEY ("id"),
    FOREIGN KEY ("tally_sheet_id") REFERENCES "tally_sheets"("id"),
    FOREIGN KEY ("final_status_id") REFERENCES "tally_sheet_statuses"("id")
);

CREATE TABLE "corrected_votes" (
    "correction_id" INTEGER NOT NULL,
    "candidacy_id" INTEGER NOT NULL,
    "vote_count" INTEGER NOT NULL CHECK ("vote_count" >= 0),
    PRIMARY KEY ("correction_id", "candidacy_id"),
    FOREIGN KEY ("correction_id") REFERENCES "corrections"("id"),
    FOREIGN KEY ("candidacy_id") REFERENCES "candidacies"("id")
);

-- TRIGGERS:

-- Trigger: the sum of votes on a tally sheet never exceeds its voters
CREATE TRIGGER "validate_vote_sum"
BEFORE INSERT ON "votes"
BEGIN
    SELECT RAISE(ABORT, 'The sum of votes exceeds the voters on the tally sheet')
    WHERE NEW."vote_count" + (SELECT "blank_votes" + "null_votes" + "challenged_votes" FROM "tally_sheets" WHERE "id" = NEW."tally_sheet_id")
        + COALESCE((SELECT SUM("vote_count") FROM "votes" WHERE "tally_sheet_id" = NEW."tally_sheet_id"), 0)
        > COALESCE((SELECT "voters" FROM "tally_sheets" WHERE "id" = NEW."tally_sheet_id"), 0);
END;

-- INDEXES: only those used by the queries in queries.sql (checked with EXPLAIN QUERY PLAN)

-- Add up the votes of a candidacy. It includes "tally_sheet_id" and "vote_count" to be a
-- covering index: SQLite answers with the index, without reading the "votes" table
CREATE INDEX "idx_votes_candidacy" ON "votes"("candidacy_id", "tally_sheet_id", "vote_count");

-- Filter tally sheets by round and count them by status
CREATE INDEX "idx_tally_sheets_election_status" ON "tally_sheets"("election_id", "status_id");

-- Votes by tally sheet and candidacy; if the JNE corrected the tally sheet, it uses the corrected value
CREATE VIEW "v_final_votes" AS
SELECT
    "tally_sheets"."id" AS "tally_sheet_id",
    "tally_sheets"."election_id",
    "votes"."candidacy_id",
    COALESCE("corrected_votes"."vote_count", "votes"."vote_count") AS "vote_count"
FROM "votes"
JOIN "tally_sheets" ON "tally_sheets"."id" = "votes"."tally_sheet_id"
LEFT JOIN "corrections" ON "corrections"."tally_sheet_id" = "tally_sheets"."id"
LEFT JOIN "corrected_votes"
    ON "corrected_votes"."correction_id" = "corrections"."id"
    AND "corrected_votes"."candidacy_id" = "votes"."candidacy_id";

-- National total by round and organization: ONPE file vs. with corrections
CREATE VIEW "v_national_result" AS
SELECT
    "elections"."round",
    "organizations"."name" AS "organization",
    SUM("votes"."vote_count") AS "file_votes",
    SUM(COALESCE("corrected_votes"."vote_count", "votes"."vote_count")) AS "final_votes"
FROM "votes"
JOIN "candidacies" ON "candidacies"."id" = "votes"."candidacy_id"
JOIN "organizations" ON "organizations"."id" = "candidacies"."organization_id"
JOIN "elections" ON "elections"."id" = "candidacies"."election_id"
LEFT JOIN "corrections" ON "corrections"."tally_sheet_id" = "votes"."tally_sheet_id"
LEFT JOIN "corrected_votes"
    ON "corrected_votes"."correction_id" = "corrections"."id"
    AND "corrected_votes"."candidacy_id" = "votes"."candidacy_id"
GROUP BY "elections"."round", "organizations"."name";

-- Compares the official result with the file and with the corrections
CREATE VIEW "v_official_difference" AS
SELECT
    "elections"."round",
    "organizations"."name" AS "organization",
    "official_results"."votes" AS "official",
    (
        SELECT SUM("vote_count") FROM "votes"
        WHERE "candidacy_id" = "candidacies"."id"
    ) AS "file",
    (
        SELECT SUM("vote_count") FROM "v_final_votes"
        WHERE "candidacy_id" = "candidacies"."id"
    ) AS "with_corrections"
FROM "official_results"
JOIN "candidacies" ON "candidacies"."id" = "official_results"."candidacy_id"
JOIN "organizations" ON "organizations"."id" = "candidacies"."organization_id"
JOIN "elections" ON "elections"."id" = "official_results"."election_id";
