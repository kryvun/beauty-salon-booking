import sqlite3
from datetime import date, timedelta

SCHEMA = """
CREATE TABLE IF NOT EXISTS clients (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS administrators (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS specialists (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS services (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL,
    duration_minutes INTEGER NOT NULL CHECK (duration_minutes > 0)
);
CREATE TABLE IF NOT EXISTS specialist_services (
    specialist_id INTEGER NOT NULL REFERENCES specialists(id),
    service_id INTEGER NOT NULL REFERENCES services(id),
    PRIMARY KEY (specialist_id, service_id)
);
CREATE TABLE IF NOT EXISTS shifts (
    id INTEGER PRIMARY KEY,
    specialist_id INTEGER NOT NULL REFERENCES specialists(id),
    starts_at TEXT NOT NULL, ends_at TEXT NOT NULL,
    CHECK (starts_at < ends_at)
);
CREATE TABLE IF NOT EXISTS appointments (
    id INTEGER PRIMARY KEY,
    client_id INTEGER NOT NULL REFERENCES clients(id),
    shift_id INTEGER NOT NULL REFERENCES shifts(id),
    service_id INTEGER NOT NULL REFERENCES services(id),
    administrator_id INTEGER REFERENCES administrators(id),
    starts_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN
        ('Pending', 'Confirmed', 'Declined', 'Cancelled', 'Completed'))
);
CREATE TABLE IF NOT EXISTS outbox (
    id INTEGER PRIMARY KEY,
    appointment_id INTEGER NOT NULL REFERENCES appointments(id),
    recipient TEXT NOT NULL, message TEXT NOT NULL, sent_at TEXT
);
"""


def connect(path):
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def initialize(db, day=None):
    db.executescript(SCHEMA)
    if db.execute("SELECT 1 FROM clients").fetchone():
        return
    day = day or date.today() + timedelta(days=7)
    with db:
        db.executemany("INSERT INTO clients VALUES (?, ?, ?)", [
            (1, "Клієнт 1", "client1@example.invalid"),
            (2, "Клієнт 2", "client2@example.invalid")])
        db.execute("INSERT INTO administrators VALUES (1, 'Адміністратор')")
        db.execute("INSERT INTO specialists VALUES (1, 'Майстер 1'), (2, 'Майстер 2')")
        db.execute("INSERT INTO services VALUES (1, 'Стрижка', 60), (2, 'Укладка', 30)")
        db.execute("INSERT INTO specialist_services VALUES (1, 1), (1, 2), (2, 1)")
        db.executemany("INSERT INTO shifts VALUES (?, ?, ?, ?)", [
            (i, i, f"{day}T09:00", f"{day}T18:00") for i in (1, 2)])
