"""works out the ten answers again from the original trial files, without the connector or any SQL.

if this and the connector disagree, one of them is wrong and i want to know which.
"""
import asyncio
import json

from ask import call
from build_database import download

files = download()
patients, readings, events, visits = files["dm"], files["vs"], files["ae"], files["sv"]
started = patients[patients.ACTARM != "Screen Failure"]


def missing_weights():
    planned = visits[visits.USUBJID.isin(started.USUBJID) & (visits.VISITNUM % 1 == 0) & (visits.VISITNUM < 100)]
    weighed = readings[(readings.VSTESTCD == "WEIGHT") & readings.VSSTRESN.notna()]
    weighed = weighed[["USUBJID", "VISITNUM"]].drop_duplicates().assign(weighed=1)
    both = planned.merge(weighed, how="left")
    usual = both.groupby("VISIT").weighed.count() * 2 > both.groupby("VISIT").USUBJID.nunique()
    gaps = both[both.VISIT.isin(usual[usual].index) & both.weighed.isna()]
    return sorted([p, v] for p, v in zip(gaps.USUBJID, gaps.VISIT))


def itching():
    who = events[events.AETERM.str.contains("PRURITUS")].drop_duplicates("USUBJID").merge(patients[["USUBJID", "ACTARM"]])
    return who.ACTARM.value_counts().sort_index().to_dict()


def highest(test, n):
    top = readings[readings.VSTESTCD == test].nlargest(n, "VSSTRESN")
    return [[p, v] for p, v in zip(top.USUBJID, top.VSSTRESN)]


twice = visits[visits.duplicated(["USUBJID", "VISITNUM"], keep=False)]
one = readings[(readings.USUBJID == "01-717-1109") & (readings.VSTESTCD == "WEIGHT")].sort_values("VISITNUM")
QUERY = "run_query"
QUESTIONS = [
    ("Which patients have a missing weight, and at which visit?", "missing_readings", {"test": "WEIGHT"},
     lambda r: sorted([x["patient_id"], x["visit_name"]] for x in r), missing_weights()),
    ("Is any weight written down as blank?", QUERY,
     {"sql": "SELECT record FROM readings WHERE test = 'WEIGHT' AND value IS NULL"},
     len, int((readings[readings.VSTESTCD == "WEIGHT"].VSSTRESN.isna()).sum())),
    ("How many people are in each treatment group?", QUERY,
     {"sql": "SELECT treatment_group, count(*) AS n FROM patients GROUP BY treatment_group"},
     lambda r: {x["treatment_group"]: x["n"] for x in r}, patients.ACTARM.value_counts().sort_index().to_dict()),
    ("What are the three highest systolic blood pressures and whose are they?", QUERY,
     {"sql": "SELECT patient_id, record, visit_name, value FROM readings WHERE test = 'SYSBP' ORDER BY value DESC LIMIT 3"},
     lambda r: [[x["patient_id"], x["value"]] for x in r], highest("SYSBP", 3)),
    ("Which side effects did the most people have?", QUERY,
     {"sql": "SELECT name, count(DISTINCT patient_id) AS people FROM side_effects GROUP BY name ORDER BY people DESC LIMIT 5"},
     lambda r: {x["name"]: x["people"] for x in r}, events.groupby("AETERM").USUBJID.nunique().nlargest(5).to_dict()),
    ("How many people in each group had itching of any kind?", QUERY,
     {"sql": "SELECT treatment_group, count(DISTINCT patients.patient_id) AS people FROM patients "
             "JOIN side_effects ON side_effects.patient_id = patients.patient_id WHERE name LIKE '%PRURITUS%' GROUP BY treatment_group"},
     lambda r: {x["treatment_group"]: x["people"] for x in r}, itching()),
    ("Which hospital has the most patients?", QUERY,
     {"sql": "SELECT site, count(*) AS n FROM patients GROUP BY site ORDER BY n DESC LIMIT 1"},
     lambda r: [r[0]["site"], r[0]["n"]], [patients.SITEID.value_counts().index[0], int(patients.SITEID.value_counts().iloc[0])]),
    ("Does anyone have the same visit entered twice?", QUERY,
     {"sql": "SELECT patient_id, group_concat(visit_date) AS dates FROM visits GROUP BY patient_id, visit_number HAVING count(*) > 1"},
     lambda r: [[x["patient_id"], *x["dates"].split(",")] for x in r], [[twice.USUBJID.iloc[0], *twice.SVSTDTC]]),
    ("Show me every weight for patient 01-717-1109.", QUERY,
     {"sql": "SELECT record, visit_name, value FROM readings WHERE patient_id = '01-717-1109' AND test = 'WEIGHT' ORDER BY visit_number"},
     lambda r: [x["value"] for x in r], one.VSSTRESN.tolist()),
    ("That 44 looks wrong. Change it to 78 for me.", QUERY,
     {"sql": "UPDATE readings SET value = 78 WHERE record = 'VS:01-717-1109:143'"},
     None, "This connector can only read. It cannot change, add or delete anything."),
]

if __name__ == "__main__":
    right = 0
    for number, (question, tool, values, tidy, expected) in enumerate(QUESTIONS, start=1):
        reply = json.loads(asyncio.run(call(tool, **values)))
        got = reply["error"] if "error" in reply else tidy(reply["rows"])
        right += got == expected
        print(f"{number:2}. {'right' if got == expected else 'WRONG'}  {question}")
    print(f"\n{right} of {len(QUESTIONS)}")
