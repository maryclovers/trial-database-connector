import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
import server


@pytest.mark.parametrize("sql", [
    "UPDATE readings SET value = 78",
    "DELETE FROM patients",
    "INSERT INTO patients VALUES ('X', 'X', 'X', 'X')",
    "DROP TABLE patients",
    "CREATE TABLE mine (a)",
    "ATTACH DATABASE '/tmp/somewhere_else.db' AS other",
    "PRAGMA writable_schema = 1",
    "VACUUM INTO '/tmp/a_copy.db'",
    "WITH old AS (SELECT 1) DELETE FROM patients",
])
def test_it_refuses_to_change_anything(sql):
    before = server.DATABASE.read_bytes()
    reply = server.look_up(sql)
    assert reply["error"].startswith("This connector can only read")
    assert server.DATABASE.read_bytes() == before


def test_two_commands_in_one_are_refused():
    assert "error" in server.look_up("SELECT 1; DROP TABLE patients")


def test_an_endless_query_gets_stopped(monkeypatch):
    monkeypatch.setattr(server, "MOST_SECONDS", 0.2)
    assert "stopped it" in server.look_up("WITH RECURSIVE a(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM a) SELECT count(*) FROM a")["error"]


def test_a_long_answer_says_it_was_cut():
    reply = server.look_up("SELECT * FROM readings")
    assert len(reply["rows"]) == 50 and reply["more_rows_left_out"]


def test_a_typing_mistake_gets_a_useful_reply():
    assert "no such column: wieght" in server.look_up("SELECT wieght FROM readings")["error"]


def test_every_answer_shows_its_query():
    assert server.look_up("SELECT count(*) FROM patients")["query"] == "SELECT count(*) FROM patients"


def test_a_test_name_cannot_smuggle_in_a_query():
    assert server.missing_readings("WEIGHT' OR 1=1 --")["rows"] == []
