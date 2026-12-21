# Peru 2021 Presidential Election: SQLite Database

Final project for CS50's Introduction to Databases with SQL, by Rodrigo Pereyra.

A SQLite database with the results of the 2021 Peruvian presidential election (first and second round), polling station by polling station, built from ONPE's open data and checked against the official results proclaimed by the JNE.

See [DESIGN.md](DESIGN.md) for the full design document (scope, entities, relationships, indexes, views and limitations).

## Files

| File | Purpose |
| --- | --- |
| `schema.sql` | Tables, indexes and views |
| `import_data.sql` | Loads the CSVs into the database |
| `queries.sql` | Example queries |
| `test.sql` | Loading, consistency and constraint tests |
| `generate_csv.py` | Converts the original ONPE files into the CSVs in `csv/` |
| `csv/` | One clean CSV per table |
| `onpe-jne-data/` | Original ONPE files and notes on the data sources |

## Build the database

Requires `sqlite3` (3.32 or later, for `.import --skip`).

```bash
sqlite3 onpe.db < schema.sql
sqlite3 onpe.db < import_data.sql
```

Then run the example queries or the tests:

```bash
sqlite3 onpe.db < queries.sql
sqlite3 onpe.db < test.sql
```

`onpe.db` (about 90 MB) is not tracked in the repository; it is rebuilt with the commands above.

## Regenerate the CSVs (optional)

The CSVs in `csv/` are already included. To rebuild them from the original ONPE files (requires Python 3, pandas and openpyxl):

```bash
python3 generate_csv.py onpe-jne-data csv
```

## Data sources

- Polling station results: National Office of Electoral Processes (ONPE), [datosabiertos.gob.pe](https://www.datosabiertos.gob.pe/).
- Official results: National Jury of Elections (JNE), resolutions 0544-2021-JNE and 0750-2021-JNE.

Details in [onpe-jne-data/Data sources and process ONPE 2021 elections.md](onpe-jne-data/Data%20sources%20and%20process%20ONPE%202021%20elections.md).
