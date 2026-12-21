# Design Document

By Rodrigo Pereyra

Video overview: https://youtu.be/SqKUf4CtwyU

## Scope

### What is the purpose of the database?

To store the results of the 2021 Peruvian presidential election, polling station by polling station and in both rounds (April 11 and June 6, 2021). It can answer where each organization won, how the vote changed between rounds, and whether the sum of the tally sheets reproduces the result proclaimed by the National Jury of Elections (Jurado Nacional de Elecciones, JNE).

The polling station data comes from the open files of the National Office of Electoral Processes (Oficina Nacional de Procesos Electorales, ONPE). The official figures come from resolutions 0544-2021-JNE and 0750-2021-JNE. The open data portal publishes the files as "License Not Specified", so it is advisable to cite ONPE when reusing them.

### Which people, places and things does it include?

- **Elections:** the first and second rounds of the 2021 presidential election.
- **Places:** 25 departments, 196 provinces and 1,874 districts in Peru, plus 5 continents, 77 countries and 213 cities abroad.
- **Polling stations and tally sheets:** 86,488 polling stations, with one tally sheet per round. Each tally sheet records eligible voters, voters, status, observation, and blank, null and challenged votes.
- **Political organizations:** the 18 from the first round, 2 of which advanced to the second, with their votes on each tally sheet.
- **Verification:** the figures proclaimed by the JNE and the 5 tally sheets it later reinstated, with their resolutions.

### What is out of scope?

- The elections for Congress and the Andean Parliament, preferential votes, and electoral processes from other years.
- Voters, polling station officials and any personal data.
- Candidates as people: votes are associated with the political organization.
- Voting venues, which do not appear in the open files.
- Socioeconomic data, such as poverty or population.

## Functional Requirements

### What can a user do?

1. Look up the votes of each organization by polling station, district, province, department or in the whole country, in either round.
2. Calculate percentages, turnout and absenteeism by area.
3. Compare a polling station or an area between rounds; for example, find the districts where the winner changed.
4. Filter tally sheets by status and by observation type.
5. Compare the sum of the tally sheets with the official result and find the tally sheets that explain the difference.
6. Record the correction of a tally sheet with its resolution, without deleting the original data.

`queries.sql` has examples of all six uses: 1 (by department and in the whole country), 2, 3 (districts where the winner changed), 4 (by status), 5 and 6 (recording a correction). `test.sql` checks the loading, the consistency of the data and the constraints.

### What can a user not do?

- Identify a voter or find out how a person voted.
- Look up results for Congress, from other years or in real time.
- Correct a tally sheet by changing its original votes: every correction goes in a separate table. This is a rule of use, because the database does not yet prevent the direct change (see *Limitations*).

## Representation

### Entities

#### Which entities and attributes are represented?

There are 14 tables in four groups.

| Group | Table | What it represents | Attributes, besides `id` |
| --- | --- | --- | --- |
| Geography | `departments` | Department of Peru or continent | `code`, `name`, `scope` |
| Geography | `provinces` | Province or country | `department_id`, `code`, `name` |
| Geography | `districts` | District or city abroad | `province_id`, `location_code`, `name` |
| Election | `elections` | Each round | `round`, `name`, `date` |
| Election | `organizations` | Political organization | `name` |
| Election | `candidacies` | Participation of an organization in a round | `election_id`, `organization_id`, `source_column` |
| Tally sheets and votes | `polling_stations` | Group of voters who vote together | `number` |
| Tally sheets and votes | `tally_sheets` | Result of a polling station in a round | `polling_station_id`, `election_id`, `district_id`, `status_id`, `observation_code`, `eligible_voters`, `voters`, `blank_votes`, `null_votes`, `challenged_votes` |
| Tally sheets and votes | `tally_sheet_statuses` | Status of the tally sheet according to ONPE | `description`, `category` |
| Tally sheets and votes | `observation_types` | Reason why a tally sheet was flagged with an observation | `code` (primary key, no `id`), `description` |
| Tally sheets and votes | `votes` | Votes of a candidacy on a tally sheet | `tally_sheet_id`, `candidacy_id`, `vote_count` (no `id`) |
| Verification | `official_results` | Figure proclaimed by the JNE | `election_id`, `concept`, `candidacy_id`, `votes`, `source` |
| Verification | `corrections` | Tally sheet reinstated by the JNE | `tally_sheet_id`, `resolution`, `final_status_id`, `voters`, `blank_votes`, `null_votes` |
| Verification | `corrected_votes` | Final votes of a reinstated tally sheet | `correction_id`, `candidacy_id`, `vote_count` (no `id`) |

Two decisions explain the less obvious tables:

- **Corrections are kept apart.** In the ONPE file, 5 tally sheets from the second round appear as annulled, but the JNE reinstated them. Storing their final values in `corrections` and `corrected_votes` preserves the original data and makes it possible to explain the difference from the official result: 410 votes for Perú Libre and 387 for Fuerza Popular.
- **Statuses have a common category.** ONPE uses different names in each round, such as "ACTA ELECTORAL NORMAL" ("NORMAL TALLY SHEET" in this database) and "CONTABILIZADA" ("COUNTED"). The `category` column of `tally_sheet_statuses` unifies them so that both rounds can be compared.

#### Why these types?

- **Codes as `TEXT`:** the location code `010101` (called *ubigeo* in Peru) and the polling station `000001` would lose their leading zeros as `INTEGER`.
- **Counts as `INTEGER`:** votes and voters are whole quantities.
- **Dates as `TEXT` in ISO format (`2021-06-06`):** SQLite has no date type, and this format sorts well and works with its date functions.
- **`voters` allows `NULL`:** the 505 tally sheets of polling stations that were not installed have no recorded voters, which is not the same as having zero.

#### Why these constraints?

- **Primary and foreign keys:** each vote must belong to a tally sheet and a candidacy that exist. In `votes` and `corrected_votes` the key is composite, so that a candidacy cannot have two counts on the same tally sheet.
- **`UNIQUE ("polling_station_id", "election_id")` in `tally_sheets`:** a polling station can only have one tally sheet per round.
- **`UNIQUE ("tally_sheet_id")` in `corrections`:** a tally sheet has at most one correction.
- **`CHECK` on counts:** there are no negative votes, every tally sheet has at least one eligible voter, and voters cannot exceed eligible voters.
- **`CHECK` on length:** geographic codes have 2, 4 or 6 characters depending on the level; the polling station number has 6 and the observation code, 1.
- **`CHECK` on values:** `round`, `scope`, `category` and `concept` only accept a closed list.
- **`CHECK` in `official_results`:** `candidacy_id` is mandatory if the concept is `CANDIDACY` and must be `NULL` in all other cases.
- **No limit of 300 eligible voters per polling station:** a first version had one, but 96 polling stations exceed it, reaching up to 306.

In addition, the `validate_vote_sum` trigger rejects a new vote if the sum of the tally sheet, including blank, null and challenged votes, exceeds its voters. A `CHECK` cannot do this, because it would have to query other rows and another table.

### Relationships

The center of the model is `tally_sheets`, which links each polling station with an election, a district and its votes.

```mermaid
erDiagram
    departments ||--o{ provinces : "contains"
    provinces ||--o{ districts : "contains"
    districts ||--o{ tally_sheets : "locates"
    polling_stations ||--|{ tally_sheets : "has one per round"
    elections ||--o{ tally_sheets : "groups"
    elections ||--|{ candidacies : "registers"
    organizations ||--|{ candidacies : "participates"
    tally_sheet_statuses ||--o{ tally_sheets : "classifies"
    observation_types |o--o{ tally_sheets : "flags"
    tally_sheets ||--o{ votes : "records"
    candidacies ||--o{ votes : "receives"
    elections ||--o{ official_results : "proclaims"
    candidacies |o--o{ official_results : "obtains"
    tally_sheets ||--o| corrections : "is corrected by"
    tally_sheet_statuses ||--o{ corrections : "final status"
    corrections ||--|{ corrected_votes : "sets"
    candidacies ||--o{ corrected_votes : "receives"

    departments {
        INTEGER id PK
        TEXT code UK
        TEXT name
        TEXT scope
    }
    provinces {
        INTEGER id PK
        INTEGER department_id FK
        TEXT code UK
        TEXT name
    }
    districts {
        INTEGER id PK
        INTEGER province_id FK
        TEXT location_code UK
        TEXT name
    }
    polling_stations {
        INTEGER id PK
        TEXT number UK
    }
    elections {
        INTEGER id PK
        INTEGER round UK
        TEXT name
        TEXT date
    }
    organizations {
        INTEGER id PK
        TEXT name UK
    }
    candidacies {
        INTEGER id PK
        INTEGER election_id FK
        INTEGER organization_id FK
        TEXT source_column
    }
    tally_sheet_statuses {
        INTEGER id PK
        TEXT description UK
        TEXT category
    }
    observation_types {
        TEXT code PK
        TEXT description
    }
    tally_sheets {
        INTEGER id PK
        INTEGER polling_station_id FK
        INTEGER election_id FK
        INTEGER district_id FK
        INTEGER status_id FK
        TEXT observation_code FK
        INTEGER eligible_voters
        INTEGER voters
        INTEGER blank_votes
        INTEGER null_votes
        INTEGER challenged_votes
    }
    votes {
        INTEGER tally_sheet_id PK, FK
        INTEGER candidacy_id PK, FK
        INTEGER vote_count
    }
    official_results {
        INTEGER id PK
        INTEGER election_id FK
        TEXT concept
        INTEGER candidacy_id FK
        INTEGER votes
        TEXT source
    }
    corrections {
        INTEGER id PK
        INTEGER tally_sheet_id FK, UK
        TEXT resolution
        INTEGER final_status_id FK
        INTEGER voters
        INTEGER blank_votes
        INTEGER null_votes
    }
    corrected_votes {
        INTEGER correction_id PK, FK
        INTEGER candidacy_id PK, FK
        INTEGER vote_count
    }
```

- **Geography:** a department contains provinces and a province contains districts. Abroad, the levels are continent, country and city.
- **Polling stations and tally sheets:** a polling station has one tally sheet per round. The district and the eligible voters are in `tally_sheets`, not in `polling_stations`, because they change between rounds in 18 and 358 polling stations, respectively.
- **Elections and organizations (many to many):** they are linked through `candidacies`. Perú Libre, for example, has two: `VOTOS_P16` in the first round and `VOTOS_P1` in the second.
- **Tally sheets and candidacies (many to many):** they are linked through `votes`. Each tally sheet of an installed polling station has one row per candidacy, even if it has zero votes.
- **Statuses and observations:** every tally sheet has a status. The observation is optional: only the 4,065 resolved tally sheets from the first round have one.
- **Official results:** they belong to an election and, if they are for an organization, also to a candidacy.
- **Corrections:** a tally sheet can have one correction, which sets the final votes of each candidacy in `corrected_votes`.

## Optimizations

### Which indexes were created and why?

Only the indexes used by the usual queries, the nine in `queries.sql` that read data, were created (query 10 only inserts a few rows). The process was to review each one with `EXPLAIN QUERY PLAN`, look for `SCAN`s of the large tables (`votes`, with 1,720,766 rows, and `tally_sheets`, with 172,976) and test which indexes eliminated them.

| Index | Columns | Why it is needed |
| --- | --- | --- |
| `idx_votes_candidacy` | `votes` (`candidacy_id`, `tally_sheet_id`, `vote_count`) | Avoids scanning `votes` in queries 1 to 4. It includes `tally_sheet_id` and `vote_count` to be a covering index: SQLite gets everything from the index, without reading the table |
| `idx_tally_sheets_election_status` | `tally_sheets` (`election_id`, `status_id`) | Makes it possible to start from the tally sheets of one round in queries 5 and 6, and to count by status in query 7 without reading the table |

This is the difference with and without the two indexes. The times are the best of five attempts:

| Query | `SCAN` of large tables without indexes | With indexes | Time without indexes | Time with indexes |
| --- | --- | --- | --- | --- |
| 1. Votes by candidate, first round | `SCAN votes` | None | 4.45 s | 1.80 s |
| 2. Votes by candidate, second round | `SCAN votes` | None | 0.43 s | 0.16 s |
| 3. Difference from the official result | `SCAN votes` (twice) | None | 5.24 s | 0.70 s |
| 4. Winner by department | `SCAN votes` | None | 0.45 s | 0.21 s |
| 5. Votes and percentage in a department | `SCAN votes` | None | 0.63 s | 0.09 s |
| 6. Turnout and absenteeism | `SCAN tally_sheets` | None | 0.09 s | 0.10 s |
| 7. Tally sheets by status | `SCAN tally_sheets` | `SCAN tally_sheets USING COVERING INDEX idx_tally_sheets_election_status` | 0.13 s | 0.11 s |
| 8. Tally sheets that explain the difference | None | None | < 0.01 s | < 0.01 s |
| 9. Districts where the winner changed | `SCAN votes` | `SCAN votes` | 1.05 s | 1.04 s |
| **Total** | | | **12.46 s** | **4.21 s** |

**The remaining `SCAN`s cannot be avoided or do not matter:**

- **Query 7:** it counts all the tally sheets, so it must go through them. It does so on the index, which is smaller than the table.
- **Queries 3 and 8:** they scan `official_results` (26 rows) and `corrected_votes` (10 rows). An index would not help on such small tables.
- **Queries 1, 2, 4 and 5:** they scan an intermediate result that is already grouped, not a table.
- **Query 9:** it adds up every vote of both rounds by district, so it must read all of `votes`. No index avoids that, and its time does not change with the two indexes.

Query 6 is not faster with the index, because one round is half of the `tally_sheets` table. The index is justified by query 5.

**Discarded indexes.** A first version had indexes on `tally_sheets` (`district_id`) and `districts` (`province_id`). They were removed because none of the queries uses them. The cost is that looking up the votes of a single district takes about 0.3 s; if that query became common, it would be worth restoring the first one.

Primary keys and `UNIQUE` constraints already create their own indexes, which appear in the plans as `INTEGER PRIMARY KEY` or `sqlite_autoindex_...`. The two indexes add about 25 MB to the database, which reaches about 87 MB (after a `VACUUM`).

### Which views were created and why?

- **`v_final_votes`:** votes by tally sheet with the corrections applied. It avoids repeating that logic in each query.
- **`v_national_result`:** total by organization and round, according to the file and with corrections. It does not build on `v_final_votes`, because the plan showed that each vote was then looked up twice. By reading `votes` only once, query 1 went down from 3.6 s to 1.8 s.
- **`v_official_difference`:** compares the JNE figure with the file and with the corrected file. With the corrections, the 20 totals by organization match.

### EXPLAIN QUERY PLAN results

Output of SQLite 3.46.1 for each query in `queries.sql` that reads data, with the final indexes. `SEARCH` means that it looks up only the necessary rows; `SCAN`, that it goes through all of them.

**Query 1. Votes by candidate, first round**

```text
QUERY PLAN
|--CO-ROUTINE v_national_result
|  |--SEARCH elections USING COVERING INDEX sqlite_autoindex_elections_1 (round=?)
|  |--SEARCH candidacies USING COVERING INDEX sqlite_autoindex_candidacies_1 (election_id=?)
|  |--SEARCH organizations USING INTEGER PRIMARY KEY (rowid=?)
|  |--SEARCH votes USING COVERING INDEX idx_votes_candidacy (candidacy_id=?)
|  |--SEARCH corrections USING COVERING INDEX sqlite_autoindex_corrections_1 (tally_sheet_id=?) LEFT-JOIN
|  |--SEARCH corrected_votes USING INDEX sqlite_autoindex_corrected_votes_1 (correction_id=? AND candidacy_id=?) LEFT-JOIN
|  `--USE TEMP B-TREE FOR GROUP BY
|--SCAN v_national_result
`--USE TEMP B-TREE FOR ORDER BY
```

**Query 2. Votes by candidate, second round**

```text
QUERY PLAN
|--CO-ROUTINE v_national_result
|  |--SEARCH elections USING COVERING INDEX sqlite_autoindex_elections_1 (round=?)
|  |--SEARCH candidacies USING COVERING INDEX sqlite_autoindex_candidacies_1 (election_id=?)
|  |--SEARCH organizations USING INTEGER PRIMARY KEY (rowid=?)
|  |--SEARCH votes USING COVERING INDEX idx_votes_candidacy (candidacy_id=?)
|  |--SEARCH corrections USING COVERING INDEX sqlite_autoindex_corrections_1 (tally_sheet_id=?) LEFT-JOIN
|  |--SEARCH corrected_votes USING INDEX sqlite_autoindex_corrected_votes_1 (correction_id=? AND candidacy_id=?) LEFT-JOIN
|  `--USE TEMP B-TREE FOR GROUP BY
|--SCAN v_national_result
`--USE TEMP B-TREE FOR ORDER BY
```

**Query 3. Difference from the official result**

```text
QUERY PLAN
|--SCAN official_results
|--SEARCH candidacies USING INTEGER PRIMARY KEY (rowid=?)
|--SEARCH organizations USING INTEGER PRIMARY KEY (rowid=?)
|--SEARCH elections USING INTEGER PRIMARY KEY (rowid=?)
|--CORRELATED SCALAR SUBQUERY 3
|  `--SEARCH votes USING COVERING INDEX idx_votes_candidacy (candidacy_id=?)
|--CORRELATED SCALAR SUBQUERY 4
|  |--SEARCH votes USING COVERING INDEX idx_votes_candidacy (candidacy_id=?)
|  |--SEARCH tally_sheets USING INTEGER PRIMARY KEY (rowid=?)
|  |--SEARCH corrections USING COVERING INDEX sqlite_autoindex_corrections_1 (tally_sheet_id=?) LEFT-JOIN
|  `--SEARCH corrected_votes USING INDEX sqlite_autoindex_corrected_votes_1 (correction_id=? AND candidacy_id=?) LEFT-JOIN
`--USE TEMP B-TREE FOR ORDER BY
```

**Query 4. Winner by department**

```text
QUERY PLAN
|--CO-ROUTINE department_votes
|  |--SEARCH candidacies USING COVERING INDEX sqlite_autoindex_candidacies_1 (election_id=?)
|  |--SEARCH organizations USING INTEGER PRIMARY KEY (rowid=?)
|  |--SEARCH votes USING COVERING INDEX idx_votes_candidacy (candidacy_id=?)
|  |--SEARCH tally_sheets USING INTEGER PRIMARY KEY (rowid=?)
|  |--SEARCH tally_sheets USING INTEGER PRIMARY KEY (rowid=?)
|  |--SEARCH districts USING INTEGER PRIMARY KEY (rowid=?)
|  |--SEARCH corrections USING COVERING INDEX sqlite_autoindex_corrections_1 (tally_sheet_id=?) LEFT-JOIN
|  |--SEARCH corrected_votes USING INDEX sqlite_autoindex_corrected_votes_1 (correction_id=? AND candidacy_id=?) LEFT-JOIN
|  |--SEARCH provinces USING INTEGER PRIMARY KEY (rowid=?)
|  |--SEARCH departments USING INTEGER PRIMARY KEY (rowid=?)
|  `--USE TEMP B-TREE FOR GROUP BY
|--SCAN department_votes
|--USE TEMP B-TREE FOR GROUP BY
`--USE TEMP B-TREE FOR ORDER BY
```

**Query 5. Votes and percentage in a department**

```text
QUERY PLAN
|--CO-ROUTINE (subquery-3)
|  |--SEARCH elections USING COVERING INDEX sqlite_autoindex_elections_1 (round=?)
|  |--SEARCH tally_sheets USING INDEX idx_tally_sheets_election_status (election_id=?)
|  |--SEARCH districts USING INTEGER PRIMARY KEY (rowid=?)
|  |--SEARCH provinces USING INTEGER PRIMARY KEY (rowid=?)
|  |--SEARCH departments USING INTEGER PRIMARY KEY (rowid=?)
|  |--SEARCH tally_sheets USING INTEGER PRIMARY KEY (rowid=?)
|  |--SEARCH votes USING INDEX sqlite_autoindex_votes_1 (tally_sheet_id=?)
|  |--SEARCH corrections USING COVERING INDEX sqlite_autoindex_corrections_1 (tally_sheet_id=?) LEFT-JOIN
|  |--SEARCH corrected_votes USING INDEX sqlite_autoindex_corrected_votes_1 (correction_id=? AND candidacy_id=?) LEFT-JOIN
|  |--SEARCH candidacies USING INTEGER PRIMARY KEY (rowid=?)
|  |--SEARCH organizations USING INTEGER PRIMARY KEY (rowid=?)
|  `--USE TEMP B-TREE FOR GROUP BY
|--SCAN (subquery-3)
`--USE TEMP B-TREE FOR ORDER BY
```

**Query 6. Turnout and absenteeism**

```text
QUERY PLAN
|--SEARCH elections USING COVERING INDEX sqlite_autoindex_elections_1 (round=?)
|--SEARCH tally_sheets USING INDEX idx_tally_sheets_election_status (election_id=?)
|--SEARCH districts USING INTEGER PRIMARY KEY (rowid=?)
|--SEARCH provinces USING INTEGER PRIMARY KEY (rowid=?)
|--SEARCH departments USING INTEGER PRIMARY KEY (rowid=?)
|--SEARCH corrections USING INDEX sqlite_autoindex_corrections_1 (tally_sheet_id=?) LEFT-JOIN
|--USE TEMP B-TREE FOR GROUP BY
`--USE TEMP B-TREE FOR ORDER BY
```

**Query 7. Tally sheets by status**

```text
QUERY PLAN
|--SCAN tally_sheets USING COVERING INDEX idx_tally_sheets_election_status
|--SEARCH tally_sheet_statuses USING INTEGER PRIMARY KEY (rowid=?)
|--SEARCH elections USING INTEGER PRIMARY KEY (rowid=?)
|--USE TEMP B-TREE FOR GROUP BY
`--USE TEMP B-TREE FOR ORDER BY
```

**Query 8. Tally sheets that explain the difference**

```text
QUERY PLAN
|--SCAN corrected_votes
|--SEARCH corrections USING INTEGER PRIMARY KEY (rowid=?)
|--SEARCH tally_sheets USING INTEGER PRIMARY KEY (rowid=?)
|--SEARCH votes USING INDEX sqlite_autoindex_votes_1 (tally_sheet_id=? AND candidacy_id=?)
|--SEARCH districts USING INTEGER PRIMARY KEY (rowid=?)
|--SEARCH polling_stations USING INTEGER PRIMARY KEY (rowid=?)
|--SEARCH candidacies USING INTEGER PRIMARY KEY (rowid=?)
|--SEARCH organizations USING INTEGER PRIMARY KEY (rowid=?)
`--USE TEMP B-TREE FOR ORDER BY
```

**Query 9. Districts where the winner changed**

```text
QUERY PLAN
|--MATERIALIZE district_ranking
|  |--CO-ROUTINE (subquery-7)
|  |  |--CO-ROUTINE (subquery-8)
|  |  |  |--MATERIALIZE district_votes
|  |  |  |  |--SCAN votes
|  |  |  |  |--SEARCH tally_sheets USING INTEGER PRIMARY KEY (rowid=?)
|  |  |  |  |--SEARCH tally_sheets USING INTEGER PRIMARY KEY (rowid=?)
|  |  |  |  |--SEARCH corrections USING COVERING INDEX sqlite_autoindex_corrections_1 (tally_sheet_id=?) LEFT-JOIN
|  |  |  |  |--SEARCH corrected_votes USING INDEX sqlite_autoindex_corrected_votes_1 (correction_id=? AND candidacy_id=?) LEFT-JOIN
|  |  |  |  |--SEARCH candidacies USING INTEGER PRIMARY KEY (rowid=?)
|  |  |  |  `--USE TEMP B-TREE FOR GROUP BY
|  |  |  |--SCAN district_votes
|  |  |  `--USE TEMP B-TREE FOR ORDER BY
|  |  |--SCAN (subquery-8)
|  |  `--USE TEMP B-TREE FOR ORDER BY
|  `--SCAN (subquery-7)
|--SCAN district_ranking
|--BLOOM FILTER ON district_ranking (position=? AND same_votes=? AND district_id=? AND election_id=?)
|--SEARCH district_ranking USING AUTOMATIC PARTIAL COVERING INDEX (position=? AND same_votes=? AND district_id=? AND election_id=?)
|--SEARCH first_organization USING INTEGER PRIMARY KEY (rowid=?)
|--SEARCH second_organization USING INTEGER PRIMARY KEY (rowid=?)
|--SEARCH districts USING INTEGER PRIMARY KEY (rowid=?)
|--SEARCH provinces USING INTEGER PRIMARY KEY (rowid=?)
|--SEARCH departments USING INTEGER PRIMARY KEY (rowid=?)
`--USE TEMP B-TREE FOR ORDER BY
```

## Limitations

### What are the limitations of the design?

- **The original votes are not fully protected.** The trigger only acts when inserting into `votes`: an `UPDATE` can leave a tally sheet with more votes than voters, and a `DELETE` can remove its votes.
- **It does not check that the vote and the candidacy belong to the same round.** A vote for a second-round candidacy can be inserted on a first-round tally sheet. The same happens in `official_results`.
- **Corrections are not validated.** Nothing checks that their votes add up to the corrected total of voters, or that they do not exceed the eligible voters.
- **`v_final_votes` only corrects the votes of the candidacies.** For the corrected voters, blank votes and null votes, `corrections` must also be queried.
- **Only one correction fits per tally sheet.** If a second resolution changed the same tally sheet, the history could not be stored.
- **It supports a single electoral process.** `round` is unique, so adding another year would require changing `elections`.
- **`v_official_difference` only compares organizations.** Blank votes, null votes and votes cast are in `official_results`, but they must be compared with another query.
- **Foreign keys depend on the connection.** SQLite does not check them unless `PRAGMA foreign_keys = ON` is executed.

### What does the database not represent well?

- **The history of a tally sheet:** its status in the file is known and, if there was a correction, the final one, but not the dates or the intermediate steps.
- **Changes in the name or boundaries of a district:** each location code stores a single name.
- **Voter behavior:** comparing rounds shows how the total of a polling station changed, not which voters changed their choice.
- **Challenged votes:** the column exists, but in the ONPE files it is always zero.
- **Alliances and candidates:** only the name of the organization is stored, without its members or its presidential ticket.
