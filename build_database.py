"""downloads the public pilot trial and puts it in a database called trial.db. run this once.

the long code in the address is one fixed version, so the numbers in the README can be repeated.
"""
import sqlite3
from pathlib import Path
from urllib.request import urlopen

import pandas as pd

HERE = Path(__file__).parent
VERSION = "398a6d33ced9359ffb58c46650a6d488811176b1"
SOURCE = f"https://raw.githubusercontent.com/phuse-org/phuse-scripts/{VERSION}/data/sdtm/cdiscpilot01/"
ROWS = {"dm": 306, "ae": 1191, "vs": 29643, "ex": 591, "ds": 596, "sv": 3559}

# file, table in my database, the column that numbers the records, then their column name and mine
TABLES = [
    ("dm", "patients", None, {"USUBJID": "patient_id", "SITEID": "site", "ACTARM": "treatment_group", "RFPENDTC": "last_contact"}),
    ("sv", "visits", "VISITNUM", {"USUBJID": "patient_id", "VISITNUM": "visit_number", "VISIT": "visit_name", "SVSTDTC": "visit_date"}),
    ("vs", "readings", "VSSEQ", {"USUBJID": "patient_id", "VISITNUM": "visit_number", "VISIT": "visit_name", "VSTPTNUM": "timepoint",
                                 "VSTESTCD": "test", "VSSTRESN": "value", "VSSTRESU": "unit", "VSSTAT": "status"}),
    ("ae", "side_effects", "AESEQ", {"USUBJID": "patient_id", "AESPID": "reference", "AETERM": "name", "AESTDTC": "start_date",
                                     "AEENDTC": "end_date", "AESEV": "severity", "AEOUT": "outcome"}),
    ("ex", "doses", "EXSEQ", {"USUBJID": "patient_id", "EXDOSE": "dose_mg", "EXENDTC": "end_date"}),
    ("ds", "departures", None, {"USUBJID": "patient_id", "DSCAT": "category", "DSSTDTC": "event_date"}),
]
DATES = ["last_contact", "visit_date", "start_date", "end_date", "event_date"]


def download(folder=HERE / "data"):
    folder.mkdir(exist_ok=True)
    files = {}
    for name, expected in ROWS.items():
        path = folder / f"{name}.xpt"
        if not path.exists():
            print("downloading", name)
            path.write_bytes(urlopen(SOURCE + path.name, timeout=120).read())
        files[name] = pd.read_sas(path, format="xport", encoding="latin-1")
        if len(files[name]) != expected:
            path.unlink()
            raise SystemExit(f"{name} has {len(files[name])} rows and should have {expected}. run this again.")
    files["ex"]["EXDOSE"] = files["ex"]["EXDOSE"].round(3)  # zero comes out of this file format as 0.000...5
    return files


def tidy(file, numbered_by, columns):
    """picks the columns i need and gives them names a person can read."""
    table = file[list(columns)].rename(columns=columns)
    if numbered_by:
        kind = numbered_by[:2] if numbered_by != "VISITNUM" else "SV"
        number = file[numbered_by].map("{:g}".format, na_action="ignore").fillna("no number")
        table.insert(0, "record", kind + ":" + table["patient_id"] + ":" + number)
    for column in table.columns:
        if column in DATES:
            table[column] = table[column].str[:10]  # drops the time of day
        if not pd.api.types.is_numeric_dtype(table[column]):
            table[column] = table[column].replace("", None)  # one kind of blank, so NULL always means blank
    return table


def make_database(files, path=":memory:"):
    database = sqlite3.connect(path)
    database.executescript((HERE / "schema.sql").read_text())
    for file, table, numbered_by, columns in TABLES:
        tidy(files[file], numbered_by, columns).to_sql(table, database, if_exists="append", index=False)
    database.commit()
    return database


if __name__ == "__main__":
    target = HERE / "trial.db"
    target.unlink(missing_ok=True)
    database = make_database(download(), target)
    for _, table, _, _ in TABLES:
        print(f"{database.execute(f'SELECT count(*) FROM {table}').fetchone()[0]:7,}  {table}")
    print("done, the database is trial.db")
