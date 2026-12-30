"""lets Claude look things up in the trial database. it can read and it can never write.

there are three locks on that, because i do not want to rely on just one.
1. the file is opened in read only mode, so SQLite itself refuses to write.
2. every step of every query is checked, and only reading is allowed.
3. a query that takes too long or returns too much gets stopped.
"""
import sqlite3
import time
from pathlib import Path

from mcp.server.mcpserver import MCPServer

DATABASE = Path(__file__).parent / "trial.db"
MOST_ROWS = 50
MOST_SECONDS = 5
READING = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}

server = MCPServer("trial-database", instructions=(
    "A clinical trial of a skin patch for Alzheimer's disease, 306 patients, read only. "
    "Call list_tables first. Always tell the person which records your answer came from, using the record column. "
    "If the database does not hold the answer, say so."))


def only_reading(action, *_):
    return sqlite3.SQLITE_OK if action in READING else sqlite3.SQLITE_DENY


def look_up(sql, values=()):
    """runs one query and gives back the rows, the query and whether anything was left out."""
    if not DATABASE.exists():
        return {"error": "There is no database yet. Run python build_database.py first."}
    database = sqlite3.connect(f"file:{DATABASE}?mode=ro", uri=True)
    database.set_authorizer(only_reading)
    stop_at = time.monotonic() + MOST_SECONDS
    database.set_progress_handler(lambda: time.monotonic() > stop_at, 10_000)
    try:
        found = database.execute(sql, values)
        columns = [c[0] for c in found.description or []]
        rows = found.fetchmany(MOST_ROWS + 1)
    except sqlite3.Error as problem:
        reason = str(problem)
        if "authoriz" in reason or "readonly" in reason:
            reason = "This connector can only read. It cannot change, add or delete anything."
        elif "interrupted" in reason:
            reason = f"That took longer than {MOST_SECONDS} seconds, so I stopped it. Ask for something smaller."
        return {"error": reason, "query": sql}
    finally:
        database.close()
    return {"rows": [dict(zip(columns, r)) for r in rows[:MOST_ROWS]], "query": sql,
            "more_rows_left_out": len(rows) > MOST_ROWS}


@server.tool()
def list_tables() -> str:
    """What is in the database, table by table, with a note on every column. Start here."""
    return (Path(__file__).parent / "schema.sql").read_text()


@server.tool()
def missing_readings(test: str) -> dict:
    """Patients who came to a planned visit where a test was expected and has no value.

    test is one of SYSBP, DIABP, PULSE, TEMP, WEIGHT or HEIGHT.
    Covers two different things. The reading was written down as blank, or there is no row for it at all.
    A visit counts as expecting the test when more than half of the patients who came to it have one.
    People who were screened and never started the trial are left out, because nobody measured them after that.
    """
    return look_up("""
        WITH started AS (
            SELECT patient_id, treatment_group FROM patients WHERE treatment_group <> 'Screen Failure'
        ),
        expected AS (
            SELECT visits.visit_name
            FROM visits
            JOIN started ON started.patient_id = visits.patient_id
            LEFT JOIN readings ON readings.patient_id = visits.patient_id
                AND readings.visit_number = visits.visit_number AND readings.test = ?1 AND readings.value IS NOT NULL
            WHERE visits.visit_number = CAST(visits.visit_number AS INTEGER) AND visits.visit_number < 100
            GROUP BY visits.visit_name
            HAVING count(DISTINCT readings.patient_id) * 2 > count(DISTINCT visits.patient_id)
        )
        SELECT visits.patient_id, started.treatment_group, visits.visit_name, visits.visit_date, readings.record,
               CASE WHEN readings.id IS NULL THEN 'no row at all' ELSE coalesce(readings.status, 'blank') END AS why
        FROM visits
        JOIN started ON started.patient_id = visits.patient_id
        JOIN expected ON expected.visit_name = visits.visit_name
        LEFT JOIN readings ON readings.patient_id = visits.patient_id
            AND readings.visit_number = visits.visit_number AND readings.test = ?1
        WHERE readings.value IS NULL
        ORDER BY visits.patient_id, visits.visit_number""", (test.upper(),))


@server.tool()
def run_query(sql: str) -> dict:
    """Runs one SELECT query and returns up to 50 rows, with the query that was run.

    Include the record column wherever the table has one, so the person can find the original.
    Anything that would change the data is refused.
    """
    return look_up(sql)


if __name__ == "__main__":
    server.run()
