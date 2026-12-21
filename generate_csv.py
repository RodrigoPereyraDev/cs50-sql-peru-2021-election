"""
generate_csv.py
===============

Converts the original ONPE files (2021 elections, first and second round,
results by polling station) into one clean CSV for each table in the model.
Afterwards, each CSV must be imported into its table.

How to use it
-------------
    python3 generate_csv.py <onpe_folder> <csv_folder>

    <onpe_folder>   folder with these 4 files (public domain):
                      polling_station_results_first_round_2021.zip
                      polling_station_results_second_round_2021.zip
                      data_dictionary_first_round_2021.xlsx
                      data_dictionary_second_round_2021.xlsx
    <csv_folder>    folder where the CSVs will be saved (created if missing)

Example:
    python3 generate_csv.py onpe-jne-data csv

Requirements: Python 3, pandas and openpyxl.

Output format
-------------
- One file per table, with a header row, UTF-8 and comma-separated.
- The first column is the `id` of each table (except in the junction tables
  votes and corrected_votes, and in observation_types, whose key is the code).
- The ids are assigned by this script (1, 2, 3...), and the foreign keys
  already point to those ids. So your .sql must import the id columns as they
  are and respect the dependency order (see TABLE_ORDER below).
- A missing value (NULL) is left as an empty cell. WATCH OUT: the .import
  command of sqlite3 imports an empty cell as the empty text '' and not as
  NULL. After importing, convert them, for example:
      UPDATE tally_sheets SET voters = NULL WHERE voters = '';
  The columns that may be empty are:
      tally_sheets.observation_code, tally_sheets.voters,
      official_results.candidacy_id

Language
--------
The ONPE files are in Spanish. This script translates statuses, observation
types, and the names of continents, countries and cities abroad. The names of
political organizations and of places in Peru are proper nouns and stay as
they are. The column names of the ONPE files (VOTOS_P1, N_CVAS...) also stay,
because they must match the original files.

Steps
-----
    Step 0. Read the arguments
    Step 1. Read the ONPE CSVs and clean them
    Step 2. Geography: departments, provinces, districts
    Step 3. Polling stations
    Step 4. Elections
    Step 5. Tally sheet statuses
    Step 6. Observation types
    Step 7. Organizations and candidacies
    Step 8. Tally sheets and votes
    Step 9. Official JNE results and corrections to 5 tally sheets
    Step 10. Write the CSVs and show a summary
"""

import os
import sys
import zipfile

import pandas as pd


# Order in which the tables must be imported: each one only points (with
# foreign keys) to tables that appear earlier in the list.
TABLE_ORDER = [
    "departments", "provinces", "districts", "polling_stations", "elections",
    "organizations", "candidacies", "tally_sheet_statuses", "observation_types",
    "tally_sheets", "votes", "official_results", "corrections", "corrected_votes",
]

# Columns of each CSV, in this order.
COLUMNS = {
    "departments":          ["id", "code", "name", "scope"],
    "provinces":            ["id", "department_id", "code", "name"],
    "districts":            ["id", "province_id", "location_code", "name"],
    "polling_stations":     ["id", "number"],
    "elections":            ["id", "round", "name", "date"],
    "organizations":        ["id", "name"],
    "candidacies":          ["id", "election_id", "organization_id", "source_column"],
    "tally_sheet_statuses": ["id", "description", "category"],
    "observation_types":    ["code", "description"],
    "tally_sheets":         ["id", "polling_station_id", "election_id", "district_id", "status_id",
                             "observation_code", "eligible_voters", "voters",
                             "blank_votes", "null_votes", "challenged_votes"],
    "votes":                ["tally_sheet_id", "candidacy_id", "vote_count"],
    "official_results":     ["id", "election_id", "concept", "candidacy_id", "votes", "source"],
    "corrections":          ["id", "tally_sheet_id", "resolution", "final_status_id",
                             "voters", "blank_votes", "null_votes"],
    "corrected_votes":      ["correction_id", "candidacy_id", "vote_count"],
}


# =============================================================================
# How we store the rows while we work
# =============================================================================
#
# Without a database, there is no SQLite to give us an automatic id. We do it
# ourselves: each table is a list of rows (tuples) and the id of a new row is
# simply "how many rows there are already + 1". This is the same thing an
# INTEGER PRIMARY KEY would do when inserting into an empty table.

tables = {name: [] for name in TABLE_ORDER}


def add_row(table, *values):
    """
    Adds a row with an automatic id to `table` and returns that id.
    Example: add_row("polling_stations", "000001") stores (1, "000001") and returns 1.
    """
    new_id = len(tables[table]) + 1
    tables[table].append((new_id, *values))
    return new_id


# =============================================================================
# STEP 0. Arguments
# =============================================================================

def read_arguments():
    if len(sys.argv) != 3:
        print("Usage: python3 generate_csv.py <onpe_folder> <csv_folder>")
        sys.exit(1)
    return sys.argv[1], sys.argv[2]


# =============================================================================
# STEP 1. Read and clean the ONPE data
# =============================================================================

def read_csv_inside_zip(onpe_folder, zip_name):
    """
    Each ONPE .zip contains a single CSV; we read it without extracting it.

    Format details:
      - Semicolon (;) separator and latin-1 encoding.
      - The second round ends each line with an extra ';': without
        index_col=False, pandas shifts every column by one place.
      - dtype=str so leading zeros are not lost ('010101', '000123').
    """
    zip_path = os.path.join(onpe_folder, zip_name)
    with zipfile.ZipFile(zip_path) as open_zip:
        csv_name = open_zip.namelist()[0]
        with open_zip.open(csv_name) as csv_file:
            return pd.read_csv(csv_file, sep=";", encoding="latin-1",
                               dtype=str, index_col=False)


def clean_onpe_table(table):
    """Removes extra spaces and converts the numeric columns."""
    # "ANULADA   " -> "ANULADA"
    table["DESCRIP_ESTADO_ACTA"] = table["DESCRIP_ESTADO_ACTA"].str.strip()

    # Votes and voters go from text to number; empty cells become NaN.
    for column in table.columns:
        if column.startswith("VOTOS") or column == "N_CVAS":
            table[column] = pd.to_numeric(table[column])

    table["N_ELEC_HABIL"] = table["N_ELEC_HABIL"].astype(int)
    return table


def number_or_zero(value):
    """Integer, or 0 if the cell is empty."""
    return 0 if pd.isna(value) else int(value)


def number_or_null(value):
    """Integer, or None (empty cell in the CSV) if the cell is empty."""
    return None if pd.isna(value) else int(value)


def text_or_null(value):
    """Text, or None if the cell is empty."""
    return None if pd.isna(value) else value


# =============================================================================
# STEP 2. Geography
# =============================================================================
#
# The location code (called "ubigeo" in Peru) has 6 hierarchical digits: 2 for
# the department, 2 for the province and 2 for the district (14|01|01 = Lima,
# Lima, Lima). Those that start with 91 or higher are abroad.

# Spanish name -> English name. They are only applied to places abroad. A name
# that is not listed is written the same way in both languages.
CONTINENTS_IN_ENGLISH = {
    "AMERICA": "AMERICAS",
    "EUROPA":  "EUROPE",
}

COUNTRIES_IN_ENGLISH = {
    # Africa
    "ARGELIA":                    "ALGERIA",
    "REPUBLICA ARABE DE EGIPTO":  "ARAB REPUBLIC OF EGYPT",
    "MARRUECOS":                  "MOROCCO",
    "SUDAFRICA":                  "SOUTH AFRICA",
    # Americas
    "ANTILLAS HOLANDESAS":        "NETHERLANDS ANTILLES",
    "BRASIL":                     "BRAZIL",
    "ESTADOS UNIDOS DE AMERICA":  "UNITED STATES OF AMERICA",
    "REPUBLICA DOMINICANA":       "DOMINICAN REPUBLIC",
    "TRINIDAD TOBAGO":            "TRINIDAD AND TOBAGO",
    "GUAYANA FRANCESA":           "FRENCH GUIANA",
    # Asia
    "REPUBLICA DE COREA DEL SUR": "SOUTH KOREA",
    "REPUBLICA POPULAR CHINA":    "PEOPLE'S REPUBLIC OF CHINA",
    "JAPON":                      "JAPAN",
    "LIBANO":                     "LEBANON",
    "TAILANDIA":                  "THAILAND",
    "JORDANIA":                   "JORDAN",
    "TURQUIA":                    "TURKEY",
    "ARABIA SAUDITA":             "SAUDI ARABIA",
    "SINGAPUR":                   "SINGAPORE",
    "MALASIA":                    "MALAYSIA",
    "FILIPINAS":                  "PHILIPPINES",
    "EMIRATOS ARABES UNIDOS":     "UNITED ARAB EMIRATES",
    # Europe
    "ALEMANIA":                   "GERMANY",
    "BELGICA":                    "BELGIUM",
    "REPUBLICA CHECA":            "CZECH REPUBLIC",
    "DINAMARCA":                  "DENMARK",
    "ESPAÑA":                     "SPAIN",
    "FINLANDIA":                  "FINLAND",
    "FRANCIA":                    "FRANCE",
    "GRAN BRETAÑA":               "GREAT BRITAIN",
    "GRECIA":                     "GREECE",
    "HOLANDA":                    "NETHERLANDS",
    "HUNGRIA":                    "HUNGARY",
    "ITALIA":                     "ITALY",
    "IRLANDA":                    "IRELAND",
    "GRAN DUCADO DE LUXEMBURGO":  "GRAND DUCHY OF LUXEMBOURG",
    "NORUEGA":                    "NORWAY",
    "POLONIA":                    "POLAND",
    "RUMANIA":                    "ROMANIA",
    "SUECIA":                     "SWEDEN",
    "SUIZA":                      "SWITZERLAND",
    "RUSIA":                      "RUSSIA",
    "CROACIA":                    "CROATIA",
    "UCRANIA":                    "UKRAINE",
    "BIELORRUSIA":                "BELARUS",
    "MACEDONIA DEL NORTE":        "NORTH MACEDONIA",
    "PRINCIPADO DE ANDORRA":      "PRINCIPALITY OF ANDORRA",
    # Oceania
    "NUEVA ZELANDA":              "NEW ZEALAND",
}

CITIES_IN_ENGLISH = {
    # Africa
    "ARGEL":                          "ALGIERS",
    "EL CAIRO":                       "CAIRO",
    "JOHANNESBURGO":                  "JOHANNESBURG",
    # Americas
    "MANAOS":                         "MANAUS",
    "LA HABANA":                      "HAVANA",
    "NUEVA ORLEANS":                  "NEW ORLEANS",
    "NUEVA YORK":                     "NEW YORK",
    "SEATLE":                         "SEATTLE",
    "NUEVA JERSEY":                   "NEW JERSEY",
    "CAROLINA DEL NORTE (CHARLOTTE)": "NORTH CAROLINA (CHARLOTTE)",
    "GUATEMALA":                      "GUATEMALA CITY",
    "PUERTO PRINCIPE":                "PORT-AU-PRINCE",
    "CIUDAD DE MEXICO":               "MEXICO CITY",
    "PANAMA":                         "PANAMA CITY",
    "PUERTO ESPAÑA":                  "PORT OF SPAIN",
    "CAYENA":                         "CAYENNE",
    # Asia
    "SEUL":                           "SEOUL",
    "BEIJING (PEKIN)":                "BEIJING (PEKING)",
    "NUEVA DELHI":                    "NEW DELHI",
    "TOKIO":                          "TOKYO",
    "ESTAMBUL":                       "ISTANBUL",
    "RIAD":                           "RIYADH",
    "TEHERAN":                        "TEHRAN",
    "SINGAPUR":                       "SINGAPORE",
    "AL - KUWAIT":                    "KUWAIT CITY",
    # Europe
    "HAMBURGO":                       "HAMBURG",
    "COLONIA":                        "COLOGNE",
    "VIENA":                          "VIENNA",
    "AMBERES":                        "ANTWERP",
    "BRUSELAS":                       "BRUSSELS",
    "GANTE":                          "GHENT",
    "LIEJA":                          "LIEGE",
    "PRAGA":                          "PRAGUE",
    "COPENHAGUE":                     "COPENHAGEN",
    "SEVILLA":                        "SEVILLE",
    "BURDEOS":                        "BORDEAUX",
    "ESTRASBURGO":                    "STRASBOURG",
    "MARSELLA":                       "MARSEILLE",
    "NIZA":                           "NICE",
    "LONDRES":                        "LONDON",
    "ATENAS":                         "ATHENS",
    "SALONICA":                       "THESSALONIKI",
    "BOLONIA":                        "BOLOGNA",
    "FLORENCIA":                      "FLORENCE",
    "GENOVA":                         "GENOA",
    "NAPOLES":                        "NAPLES",
    "ROMA":                           "ROME",
    "MARCAS":                         "MARCHE",
    "LUXEMBURGO":                     "LUXEMBOURG",
    "VARSOVIA":                       "WARSAW",
    "LISBOA":                         "LISBON",
    "BUCAREST":                       "BUCHAREST",
    "ESTOCOLMO":                      "STOCKHOLM",
    "BERNA":                          "BERN",
    "GINEBRA":                        "GENEVA",
    "MOSCU":                          "MOSCOW",
    "SAN PETERSBURGO":                "SAINT PETERSBURG",
    # Oceania
    "CAMBERRA":                       "CANBERRA",
    "SIDNEY":                         "SYDNEY",
}


def is_abroad(code):
    """True if a location code (2, 4 or 6 digits) is outside Peru."""
    return code[:2] >= "91"


def place_name(code, name, names_in_english):
    """English name of a place abroad; places in Peru keep their name."""
    return names_in_english.get(name, name) if is_abroad(code) else name


def build_geography(first_round, second_round):
    columns = ["UBIGEO", "DEPARTAMENTO", "PROVINCIA", "DISTRITO"]

    # We combine both rounds (18 polling stations abroad change their location
    # code) and keep the first appearance of each location code.
    geography = pd.concat([first_round[columns], second_round[columns]]).drop_duplicates("UBIGEO")

    # In the second round, the letter Ñ arrives as '¿¿'. We repair it.
    for column in ["DEPARTAMENTO", "PROVINCIA", "DISTRITO"]:
        geography[column] = geography[column].str.replace("¿¿", "Ñ", regex=False)

    geography["DEPARTMENT_CODE"] = geography["UBIGEO"].str[:2]
    geography["PROVINCE_CODE"] = geography["UBIGEO"].str[:4]

    # Dictionaries {code: id} to link each level with the one above it.
    department_ids = {}
    for _, row in geography.drop_duplicates("DEPARTMENT_CODE").iterrows():
        code = row["DEPARTMENT_CODE"]
        scope = "ABROAD" if is_abroad(code) else "PERU"
        name = place_name(code, row["DEPARTAMENTO"], CONTINENTS_IN_ENGLISH)
        department_ids[code] = add_row("departments", code, name, scope)

    province_ids = {}
    for _, row in geography.drop_duplicates("PROVINCE_CODE").iterrows():
        code = row["PROVINCE_CODE"]
        name = place_name(code, row["PROVINCIA"], COUNTRIES_IN_ENGLISH)
        province_ids[code] = add_row("provinces", department_ids[code[:2]], code, name)

    district_ids = {}
    for _, row in geography.iterrows():
        location_code = row["UBIGEO"]
        name = place_name(location_code, row["DISTRITO"], CITIES_IN_ENGLISH)
        district_ids[location_code] = add_row("districts", province_ids[location_code[:4]],
                                              location_code, name)

    return district_ids


# =============================================================================
# STEP 3. Polling stations (the same 86,488 in both rounds)
# =============================================================================

def build_polling_stations(first_round):
    return {number: add_row("polling_stations", number)
            for number in sorted(set(first_round["MESA_DE_VOTACION"]))}


# =============================================================================
# STEP 4. Elections (one row per round)
# =============================================================================

def build_elections():
    return {
        1: add_row("elections", 1, "2021 General Elections, first round", "2021-04-11"),
        2: add_row("elections", 2, "2021 Second Presidential Election", "2021-06-06"),
    }


# =============================================================================
# STEP 5. Tally sheet statuses
# =============================================================================
#
# Original ONPE name -> (name in English, common category to compare both rounds).

STATUSES_AND_CATEGORIES = {
    # First round
    "ACTA ELECTORAL NORMAL":   ("NORMAL TALLY SHEET",            "COUNTED"),
    "ACTA ELECTORAL RESUELTA": ("RESOLVED TALLY SHEET",          "RESOLVED"),
    "MESA NO INSTALADA":       ("POLLING STATION NOT INSTALLED", "NOT INSTALLED"),
    # Second round
    "CONTABILIZADA":           ("COUNTED",                       "COUNTED"),
    "COMPUTADA RESUELTA":      ("COUNTED AFTER RESOLUTION",      "RESOLVED"),
    "ANULADA":                 ("ANNULLED",                      "ANNULLED"),
    "EN PROCESO":              ("IN PROCESS",                    "IN PROCESS"),
    "SIN INSTALAR":            ("NOT INSTALLED",                 "NOT INSTALLED"),
}


def build_statuses():
    """Returns {original ONPE name: id}."""
    return {onpe_name: add_row("tally_sheet_statuses", description, category)
            for onpe_name, (description, category) in STATUSES_AND_CATEGORIES.items()}


# =============================================================================
# STEP 6. Observation types (first round only)
# =============================================================================
#
# This table has no numeric id: its key is the one-letter code, so we add the
# row directly without using add_row().

OBSERVATIONS_IN_ENGLISH = {
    "CON MÁS DE 1 OBSERVACIÓN":            "MORE THAN 1 OBSERVATION",
    "ACTA INCOMPLETA":                     "INCOMPLETE TALLY SHEET",
    "ERROR MATERIAL":                      "CLERICAL ERROR",
    "ACTA SIN FIRMA":                      "UNSIGNED TALLY SHEET",
    "ILEGIBILIDAD A NIVEL DE DETALLE":     "ILLEGIBLE AT DETAIL LEVEL",
    "OTRAS OBSERVACIONES":                 "OTHER OBSERVATIONS",
    "IMPUGNADA":                           "CHALLENGED",
    "ILEGIBILIDAD A NIVEL DE ACTA":        "ILLEGIBLE AT TALLY SHEET LEVEL",
    "ERROR MATERIAL AGRUPACION POLITICA":  "CLERICAL ERROR IN POLITICAL GROUP",
    "SOLICITUD NULIDAD":                   "ANNULMENT REQUEST",
    "REPROCESADA":                         "REPROCESSED",
    "ACTA SIN DATOS":                      "TALLY SHEET WITHOUT DATA",
    "EXTRAVIADA POR RESOLUCION":           "LOST, BY RESOLUTION",
    "SINIESTRADA POR RESOLUCIÓN":          "DESTROYED, BY RESOLUTION",
    "ERROR MATERIAL EN VOTO PREFERENCIAL": "CLERICAL ERROR IN PREFERENTIAL VOTE",
}


def build_observation_types(first_round_dictionary):
    sheet = first_round_dictionary["Códigos_TIPO_OBSERVACION"]
    for _, row in sheet.iloc[2:].iterrows():        # the first 2 rows are titles
        description = OBSERVATIONS_IN_ENGLISH[str(row[1]).strip()]
        tables["observation_types"].append((str(row[0]).strip(), description))


# =============================================================================
# STEP 7. Organizations and candidacies
# =============================================================================
#
# Organization = the party. Candidacy = the party in one election.
# Perú Libre is VOTOS_P16 in the first round and VOTOS_P1 in the second; both
# candidacies point to the same organization.

def build_candidacies(dictionaries, election_ids):
    organization_ids = {}   # {party name: id}
    candidacy_ids = {}      # {(round, 'VOTOS_P16'): id}

    for round_number, dictionary in dictionaries.items():
        for _, row in dictionary["Variables"].iloc[1:].iterrows():
            column_name = str(row[0])
            if not column_name.startswith("VOTOS_P"):
                continue
            party = row[1].strip()
            if party not in organization_ids:
                organization_ids[party] = add_row("organizations", party)
            candidacy_ids[(round_number, column_name)] = add_row(
                "candidacies", election_ids[round_number], organization_ids[party], column_name)

    return candidacy_ids, organization_ids


# =============================================================================
# STEP 8. Tally sheets and votes
# =============================================================================
#
# From "wide" format (one column per party) to "long" format:
#   tally_sheets: one row per polling station and round
#   votes:        one row per tally sheet and party
#
# votes has no id of its own: its key is (tally_sheet_id, candidacy_id). That
# is why its rows are added directly to the list.

def build_tally_sheets_and_votes(tables_by_round, polling_station_ids, election_ids,
                                 district_ids, status_ids, candidacy_ids):
    for round_number, table in tables_by_round.items():
        party_columns = [c for c in table.columns if c.startswith("VOTOS_P")]
        print(f"  Round {round_number}: {len(table)} tally sheets, {len(party_columns)} parties")

        for row in table.itertuples(index=False):
            # Empty voters = polling station not installed (NULL, different from 0).
            voters = number_or_null(row.N_CVAS)

            tally_sheet_id = add_row(
                "tally_sheets",
                polling_station_ids[row.MESA_DE_VOTACION],
                election_ids[round_number],
                district_ids[row.UBIGEO],          # on the tally sheet: changes in 18 polling stations
                status_ids[row.DESCRIP_ESTADO_ACTA],
                text_or_null(row.TIPO_OBSERVACION),
                row.N_ELEC_HABIL,                  # on the tally sheet: changes in 358 polling stations
                voters,
                number_or_zero(row.VOTOS_VB),
                number_or_zero(row.VOTOS_VN),
                number_or_zero(row.VOTOS_VI),
            )

            if voters is None:
                continue   # polling station not installed: there are no votes

            # We also store the zeros: "it got 0 votes" is a piece of data.
            for column in party_columns:
                tables["votes"].append((
                    tally_sheet_id,
                    candidacy_ids[(round_number, column)],
                    number_or_zero(getattr(row, column)),
                ))


# =============================================================================
# STEP 9. Official results and corrections
# =============================================================================
#
# The sum of the second-round file is 410 (Perú Libre) and 387 (Fuerza Popular)
# votes below the JNE's. The difference is 5 tally sheets marked ANULADA
# (annulled) in the file that the JNE reinstated. We store the official figures
# and the 5 corrections without touching the original data.

FIRST_ROUND_SOURCE = "Resolution 0544-2021-JNE"
SECOND_ROUND_SOURCE = "Resolution 0750-2021-JNE"

# First round: figures copied from the resolution, not from the sum of the file.
# If they came from the file, the comparison would not prove anything.
OFFICIAL_FIRST_ROUND_VOTES = {
    "PARTIDO POLITICO NACIONAL PERU LIBRE":           2724752,
    "FUERZA POPULAR":                                 1930762,
    "RENOVACION POPULAR":                             1692279,
    "AVANZA PAIS - PARTIDO DE INTEGRACION SOCIAL":    1674201,
    "ACCION POPULAR":                                 1306288,
    "JUNTOS POR EL PERU":                             1132577,
    "ALIANZA PARA EL PROGRESO":                       867025,
    "VICTORIA NACIONAL":                              814516,
    "PODEMOS PERU":                                   812721,
    "PARTIDO MORADO":                                 325608,
    "PARTIDO POPULAR CRISTIANO - PPC":                286447,
    "PARTIDO DEMOCRATICO SOMOS PERU":                 240234,
    "PARTIDO NACIONALISTA PERUANO":                   230831,
    "UNION POR EL PERU":                              101267,
    "RENACIMIENTO UNIDO NACIONAL":                    89376,
    "EL FRENTE AMPLIO POR JUSTICIA, VIDA Y LIBERTAD": 65300,
    "PERU PATRIA SEGURA":                             55644,
    "DEMOCRACIA DIRECTA":                             50802,
}

# (polling station, resolution, voters, blank, null, Perú Libre votes, Fuerza Popular votes)
REINSTATED_TALLY_SHEETS = [
    ("065836", "0667-2021-JNE", 239, 0,   9,  96, 134),   # La Unión
    ("074160", "0642-2021-JNE", 192, 8,  12, 120,  52),   # Uchiza
    ("073014", "0641-2021-JNE",  99, 2,   8,  54,  35),   # Pachiza
    ("036224", "0662-2021-JNE", 234, 1,  14,  53, 166),   # Breña
    ("042456", "0689-2021-JNE", 215, 0, 128,  87,   0),   # Pachacámac
]


def build_results_and_corrections(election_ids, status_ids, polling_station_ids,
                                  candidacy_ids, organization_ids):
    first_round = election_ids[1]
    second_round = election_ids[2]

    # The candidacies of each round, looked up by party name.
    # We invert {name: org_id} into {org_id: name}.
    organization_names = {org_id: name for name, org_id in organization_ids.items()}
    candidacies_by_name = {1: {}, 2: {}}   # {round: {party name: id}}
    for (round_number, column), candidacy_id in candidacy_ids.items():
        # Each row of candidacies is (id, election_id, organization_id, column);
        # the row with id N is at position N-1 of the list.
        org_id = tables["candidacies"][candidacy_id - 1][2]
        candidacies_by_name[round_number][organization_names[org_id]] = candidacy_id
    peru_libre = candidacies_by_name[2]["PARTIDO POLITICO NACIONAL PERU LIBRE"]
    fuerza_popular = candidacies_by_name[2]["FUERZA POPULAR"]

    # --- 9a. Official JNE figures --------------------------------------------
    # First round: 18 parties + blank votes, null votes and votes cast = 21 rows
    for party, votes in OFFICIAL_FIRST_ROUND_VOTES.items():
        add_row("official_results", first_round, "CANDIDACY",
                candidacies_by_name[1][party], votes, FIRST_ROUND_SOURCE)
    add_row("official_results", first_round,  "BLANK VOTES", None,           2190059,  FIRST_ROUND_SOURCE)
    add_row("official_results", first_round,  "NULL VOTES",  None,           1123027,  FIRST_ROUND_SOURCE)
    add_row("official_results", first_round,  "VOTES CAST",  None,           17713716, FIRST_ROUND_SOURCE)

    # Second round: 2 parties + blank votes, null votes and votes cast = 5 rows
    add_row("official_results", second_round, "CANDIDACY",   peru_libre,     8836380,  SECOND_ROUND_SOURCE)
    add_row("official_results", second_round, "CANDIDACY",   fuerza_popular, 8792117,  SECOND_ROUND_SOURCE)
    add_row("official_results", second_round, "BLANK VOTES", None,           121489,   SECOND_ROUND_SOURCE)
    add_row("official_results", second_round, "NULL VOTES",  None,           1106816,  SECOND_ROUND_SOURCE)
    add_row("official_results", second_round, "VOTES CAST",  None,           18856802, SECOND_ROUND_SOURCE)

    # --- 9b. The 5 reinstated tally sheets -----------------------------------
    # To find the id of a polling station's tally sheet in the second round, we
    # build a dictionary {(polling_station_id, election_id): tally_sheet_id}.
    tally_sheet_by_station = {(row[1], row[2]): row[0] for row in tables["tally_sheets"]}

    for station, resolution, voters, blank, null, pl_votes, fp_votes in REINSTATED_TALLY_SHEETS:
        tally_sheet_id = tally_sheet_by_station[(polling_station_ids[station], second_round)]
        correction_id = add_row("corrections", tally_sheet_id, resolution,
                                status_ids["COMPUTADA RESUELTA"], voters, blank, null)
        tables["corrected_votes"].append((correction_id, peru_libre, pl_votes))
        tables["corrected_votes"].append((correction_id, fuerza_popular, fp_votes))


# =============================================================================
# STEP 10. Write the CSVs
# =============================================================================

def write_csv(csv_folder):
    os.makedirs(csv_folder, exist_ok=True)
    print("\nRows per table:")
    for name in TABLE_ORDER:
        data = pd.DataFrame(tables[name], columns=COLUMNS[name])
        # pandas turns numeric columns that have empty cells into decimals
        # (181 -> 181.0). convert_dtypes() leaves them as integers that allow
        # empty cells, so the CSV says 181 and not 181.0.
        data = data.convert_dtypes()
        data.to_csv(os.path.join(csv_folder, name + ".csv"), index=False)
        print(f"  {name + '.csv':<26} {len(data):>10,}")


def check_against_jne():
    """
    Quick check: adds up the votes of both rounds applying the corrections and
    compares them with the JNE. If everything is right, the difference is 0.
    """
    corrected_tally_sheets = {row[1] for row in tables["corrections"]}
    total = {}
    for tally_sheet_id, candidacy_id, vote_count in tables["votes"]:
        if tally_sheet_id not in corrected_tally_sheets:
            total[candidacy_id] = total.get(candidacy_id, 0) + vote_count
    for _, candidacy_id, vote_count in tables["corrected_votes"]:
        total[candidacy_id] = total.get(candidacy_id, 0) + vote_count

    print("\nComparison with the JNE (both rounds, with corrections):")
    for row in tables["official_results"]:
        _, _, concept, candidacy_id, official, _ = row
        if concept == "CANDIDACY":
            print(f"  candidacy {candidacy_id}: our sum {total[candidacy_id]:,} | "
                  f"JNE {official:,} | difference {total[candidacy_id] - official}")


# =============================================================================
# Main program
# =============================================================================

def main():
    onpe_folder, csv_folder = read_arguments()

    print("Step 1: reading the ONPE files...")
    first_round = clean_onpe_table(
        read_csv_inside_zip(onpe_folder, "polling_station_results_first_round_2021.zip"))
    second_round = clean_onpe_table(
        read_csv_inside_zip(onpe_folder, "polling_station_results_second_round_2021.zip"))
    dictionaries = {
        1: pd.read_excel(os.path.join(onpe_folder, "data_dictionary_first_round_2021.xlsx"),
                         header=None, sheet_name=None),
        2: pd.read_excel(os.path.join(onpe_folder, "data_dictionary_second_round_2021.xlsx"),
                         header=None, sheet_name=None),
    }

    print("Step 2: geography...")
    district_ids = build_geography(first_round, second_round)
    print("Step 3: polling stations...")
    polling_station_ids = build_polling_stations(first_round)
    print("Step 4: elections...")
    election_ids = build_elections()
    print("Step 5: tally sheet statuses...")
    status_ids = build_statuses()
    print("Step 6: observation types...")
    build_observation_types(dictionaries[1])
    print("Step 7: organizations and candidacies...")
    candidacy_ids, organization_ids = build_candidacies(dictionaries, election_ids)
    print("Step 8: tally sheets and votes (takes a while)...")
    build_tally_sheets_and_votes({1: first_round, 2: second_round}, polling_station_ids,
                                 election_ids, district_ids, status_ids, candidacy_ids)
    print("Step 9: official results and corrections...")
    build_results_and_corrections(election_ids, status_ids, polling_station_ids,
                                  candidacy_ids, organization_ids)

    print("Step 10: writing the CSVs...")
    write_csv(csv_folder)
    check_against_jne()


if __name__ == "__main__":
    main()
