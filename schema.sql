-- the trial as a database. six tables of records and two small tables of rules.
--
-- patient_id is the key that ties everything together. each patient has one row in patients
-- and many rows everywhere else.
--
-- the REFERENCES lines say how the tables link up. i leave them switched off on purpose.
-- if they were on, the database would refuse a record with no owner, and i want to load it and ask about it.
--
-- the name in brackets is what the standard trial format (SDTM) calls that table.

CREATE TABLE patients (              -- (DM) one row per person
    patient_id       TEXT PRIMARY KEY,
    site             TEXT,           -- the hospital
    treatment_group  TEXT,
    last_contact     TEXT
);

CREATE TABLE visits (                -- (SV) one row per visit
    id            INTEGER PRIMARY KEY,
    record        TEXT,              -- table, patient and number, so the hospital can find it
    patient_id    TEXT REFERENCES patients (patient_id),
    visit_number  REAL,              -- extra visits get a number like 5.1
    visit_name    TEXT,
    visit_date    TEXT
);

CREATE TABLE readings (              -- (VS) blood pressure, pulse, temperature, weight, height
    id            INTEGER PRIMARY KEY,
    record        TEXT,
    patient_id    TEXT REFERENCES patients (patient_id),
    visit_number  REAL,
    visit_name    TEXT,
    timepoint     REAL,              -- lying down or standing. blank for weight, height and temperature
    test          TEXT,
    value         REAL,              -- already converted, so weight is always in kg
    unit          TEXT,
    status        TEXT               -- says NOT DONE when a reading was skipped on purpose
);

CREATE TABLE side_effects (          -- (AE) one row each time a side effect is recorded or followed up
    id          INTEGER PRIMARY KEY,
    record      TEXT,
    patient_id  TEXT REFERENCES patients (patient_id),
    reference   TEXT,                -- stays the same when one event is followed up
    name        TEXT,
    start_date  TEXT,                -- some are only a year, or a year and a month
    end_date    TEXT,
    severity    TEXT,
    outcome     TEXT
);

CREATE TABLE doses (                 -- (EX) what each patient was given, and until when
    id          INTEGER PRIMARY KEY,
    record      TEXT,
    patient_id  TEXT REFERENCES patients (patient_id),
    dose_mg     REAL,
    end_date    TEXT
);

CREATE TABLE departures (            -- (DS) finishing or leaving the study
    id          INTEGER PRIMARY KEY,
    patient_id  TEXT REFERENCES patients (patient_id),
    category    TEXT,
    event_date  TEXT
);

-- the rules live in tables too. changing a limit means changing one row, and no query has to be touched.

CREATE TABLE reading_limits (
    test         TEXT PRIMARY KEY,
    lowest       REAL,               -- what a living adult can have, with room either side
    highest      REAL,
    from_usual   REAL                -- how far from the patient's own usual before i ask. weight is in percent
);

INSERT INTO reading_limits VALUES
    ('SYSBP',   60, 250, 47),
    ('DIABP',   30, 150, 29),
    ('PULSE',   30, 200, 31),
    ('TEMP',    32,  43, 1.5),
    ('WEIGHT',  30, 200, 27),
    ('HEIGHT', 120, 210, NULL);

CREATE TABLE allowed_doses (
    treatment_group  TEXT,
    dose_mg          REAL,
    PRIMARY KEY (treatment_group, dose_mg)
);

INSERT INTO allowed_doses VALUES
    ('Placebo',               0),
    ('Xanomeline Low Dose',  54),
    ('Xanomeline High Dose', 54),    -- the high dose group starts and finishes on 54
    ('Xanomeline High Dose', 81);

-- an index is like the one at the back of a book. looking up one patient's readings no longer means reading all of them.
CREATE INDEX readings_by_patient ON readings (patient_id, test);
