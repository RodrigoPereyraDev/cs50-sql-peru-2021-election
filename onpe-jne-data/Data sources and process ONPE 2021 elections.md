# Data sources: 2021 presidential election

The polling station data is from the National Office of Electoral Processes (ONPE). The official figures used to verify it are from the National Jury of Elections (JNE). Links checked on December 20, 2026.

## Files in this folder

They were downloaded by hand from datosabiertos.gob.pe and their content is stored unchanged, in Spanish; only the file names were translated. Each `.zip` contains a CSV with 86,488 tally sheets, and each dictionary explains its columns.

| Round | Files | Source |
| --- | --- | --- |
| First (April 11, 2021) | `polling_station_results_first_round_2021.zip`, `data_dictionary_first_round_2021.xlsx` | [Results by polling station, 2021 General Elections](https://www.datosabiertos.gob.pe/dataset/resultados-por-mesa-de-las-elecciones-generales-2021-oficina-nacional-de-procesos) |
| Second (June 6, 2021) | `polling_station_results_second_round_2021.zip`, `data_dictionary_second_round_2021.xlsx` | [Results by polling station, 2021 Second Presidential Election](https://www.datosabiertos.gob.pe/dataset/resultados-por-mesa-de-la-segunda-elecci%C3%B3n-presidencial-2021-oficina-nacional-de-procesos) |

The portal publishes them as "License Not Specified". When reusing them, it is advisable to cite ONPE.

### Original columns in English

| ONPE column | Meaning |
| --- | --- |
| `UBIGEO` | Geographic location code, "DDppdd" (department, province, district) |
| `DEPARTAMENTO` | Department where the polling station was installed |
| `PROVINCIA` | Province where the polling station was installed |
| `DISTRITO` | District where the polling station was installed |
| `TIPO_ELECCION` | Type of election (presidential, congressional or parliament) |
| `MESA_DE_VOTACION` | Polling station number |
| `DESCRIP_ESTADO_ACTA` | Status of the tally sheet |
| `TIPO_OBSERVACION` | Observation type code |
| `N_CVAS` | Number of citizens who voted at the polling station, according to the tally sheet |
| `N_ELEC_HABIL` | Number of eligible voters of the polling station |
| `VOTOS_P1`, `VOTOS_P2`... | Votes of each political organization; the number changes between rounds |
| `VOTOS_VB` | Blank votes |
| `VOTOS_VN` | Null votes |
| `VOTOS_VI` | Challenged votes |

The statuses and observation types are translated in `generate_csv.py`, next to their original names.

## Official results

These figures are written in `generate_csv.py` and go to the `official_results` table.

- **First round:** [Resolution 0544-2021-JNE](https://img.lpderecho.pe/wp-content/uploads/2021/05/Resolucion-0544-2021-jne-LP.pdf), 21 figures.
- **Second round:** [Resolution 0750-2021-JNE](https://img.lpderecho.pe/wp-content/uploads/2021/07/Resolucion-0750-2021-jne-LP.pdf), 5 figures.

## Tally sheets reinstated by the JNE

The second-round file marks as annulled 5 tally sheets that the JNE reinstated. That is why it is missing 410 votes for Perú Libre and 387 for Fuerza Popular. Their final values come from the [ONPE historical portal](https://resultadoshistorico.onpe.gob.pe), which only opens from a browser, and go to the `corrections` and `corrected_votes` tables.

| Polling station | District | Resolution | Perú Libre | Fuerza Popular |
| --- | --- | --- | --- | --- |
| 036224 | Breña | [0662-2021-JNE](https://leyes.congreso.gob.pe/Documentos/2016_2021/Boletin_de_Normas_Legales/NL20210622.pdf) (p. 57) | 53 | 166 |
| 042456 | Pachacámac | [0689-2021-JNE](https://leyes.congreso.gob.pe/Documentos/2016_2021/Boletin_de_Normas_Legales/NL20210623.pdf) (p. 136) | 87 | 0 |
| 065836 | La Unión | [0667-2021-JNE](https://busquedas.elperuano.pe/dispositivo/NL/1965875-1) | 96 | 134 |
| 073014 | Pachiza | [0641-2021-JNE](https://leyes.congreso.gob.pe/Documentos/2016_2021/Boletin_de_Normas_Legales/NL20210622.pdf) (p. 26) | 54 | 35 |
| 074160 | Uchiza | [0642-2021-JNE](https://leyes.congreso.gob.pe/Documentos/2016_2021/Boletin_de_Normas_Legales/NL20210623.pdf) (p. 67) | 120 | 52 |

With these corrections, the results of both rounds match those of the JNE.

## From the files to the database

From the main project folder, with `pandas` and `openpyxl` installed:

```bash
python3 generate_csv.py onpe-jne-data csv
sqlite3 onpe.db < schema.sql
sqlite3 onpe.db < import_data.sql
```

`generate_csv.py` cleans the original files and creates one CSV per table. Its comments explain each step.

## Previous work

The repository [saffron29/tarea_3](https://github.com/saffron29/tarea_3) used the same data and served as a starting point. In the second round it was missing 797 votes, which are those of the 5 tally sheets above.
