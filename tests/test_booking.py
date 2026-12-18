import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date, datetime
from pathlib import Path
from sqlite3 import IntegrityError
from tempfile import TemporaryDirectory
from threading import Barrier

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import appointments as app
import db

DAY = date(2030, 6, 10)
NOW = datetime(2030, 6, 9, 12)
START = datetime(2030, 6, 10, 10)
END = datetime(2030, 6, 10, 11)
ADMIN = {"administratorId": 1}
OWNER = {"clientId": 1}


def visit(time="10:00", **fields):
    data = dict(clientId=1, serviceId=1, shiftId=1, startsAt=f"{DAY}T{time}")
    return {**data, **fields}


class BookingTest(unittest.TestCase):
    def setUp(self):
        self.conn = db.connect(":memory:")
        self.addCleanup(self.conn.close)
        db.initialize(self.conn, DAY)

    def counts(self):
        return tuple(self.conn.execute(
            "SELECT (SELECT COUNT(*) FROM appointments), (SELECT COUNT(*) FROM outbox)"
        ).fetchone())

    def test_book_creates_one_pending_visit_and_receipt(self):
        result = app.book(self.conn, visit(), NOW)
        self.assertEqual(result["status"], "Pending")
        self.assertIsNone(result["administratorId"])
        self.assertEqual(self.counts(), (1, 1))
        msg = self.conn.execute("SELECT * FROM outbox").fetchone()
        self.assertEqual(msg["appointment_id"], result["id"])
        self.assertEqual(msg["recipient"], "client1@example.invalid")
        self.assertIsNone(msg["sent_at"])

    def test_overlap_even_if_start_times_are_different(self):
        app.book(self.conn, visit(), NOW)
        app.change(self.conn, 1, "confirm", ADMIN, NOW)
        for time in ("09:30", "10:00", "10:30"):
            with self.subTest(time=time), self.assertRaisesRegex(app.Refused, "підтверджений"):
                app.book(self.conn, visit(time, clientId=2), NOW)
        self.assertEqual(self.counts(), (1, 2))

    def test_distinct_specialist_and_back_to_back(self):
        app.book(self.conn, visit(), NOW)
        app.book(self.conn, visit(shiftId=2, clientId=2), NOW)
        app.book(self.conn, visit("11:00", clientId=2), NOW)
        app.change(self.conn, 1, "confirm", ADMIN, NOW)
        self.assertEqual(self.counts(), (3, 4))
        self.assertEqual([app.get(self.conn, n)["status"] for n in (2, 3)], ["Pending", "Pending"])

    def test_admin_chooses_second_request(self):
        app.book(self.conn, visit(), NOW)
        app.book(self.conn, visit(clientId=2), NOW)
        self.assertEqual([app.get(self.conn, n)["status"] for n in (1, 2)], ["Pending", "Pending"])
        app.change(self.conn, 2, "confirm", ADMIN, NOW)
        self.assertEqual(app.get(self.conn, 1)["status"], "Declined")
        self.assertEqual(app.get(self.conn, 2)["status"], "Confirmed")
        self.assertEqual(self.counts(), (2, 4))
        with self.assertRaises(app.Refused):
            app.change(self.conn, 1, "confirm", ADMIN, NOW)
        app.change(self.conn, 2, "cancel", {"clientId": 2}, NOW)
        self.assertEqual(app.get(self.conn, 1)["status"], "Declined")

    def test_only_overlapping_intervals_declined(self):
        app.book(self.conn, visit("10:00"), NOW)
        app.book(self.conn, visit("10:30", clientId=2, serviceId=2), NOW)
        app.book(self.conn, visit("11:00", clientId=2), NOW)
        app.change(self.conn, 1, "confirm", ADMIN, NOW)
        self.assertEqual(app.get(self.conn, 2)["status"], "Declined")
        self.assertEqual(app.get(self.conn, 3)["status"], "Pending")

    def test_confirmation_is_atomic(self):
        app.book(self.conn, visit(), NOW)
        app.book(self.conn, visit(clientId=2), NOW)
        self.conn.execute("""CREATE TRIGGER fail_for_other BEFORE INSERT ON outbox
            WHEN NEW.appointment_id=2 BEGIN SELECT RAISE(ABORT, 'test error'); END""")
        with self.assertRaises(IntegrityError):
            app.change(self.conn, 1, "confirm", ADMIN, NOW)
        self.assertEqual([app.get(self.conn, n)["status"] for n in (1, 2)], ["Pending", "Pending"])
        self.assertEqual(self.counts(), (2, 2))

    def test_shift_limits_and_skill(self):
        for data in (visit("08:59"), visit("17:01"), visit(serviceId=2, shiftId=2)):
            with self.assertRaises(app.Refused):
                app.book(self.conn, data, NOW)
        self.assertEqual(self.counts(), (0, 0))
        app.book(self.conn, visit("17:00"), NOW)

    def test_time_and_input_checks(self):
        for data in (visit("24:00"), visit(serviceId=True), visit(clientId=8),
                     visit(startsAt="2030-06-10"), visit(shiftId=0)):
            with self.assertRaises(app.Refused):
                app.book(self.conn, data, NOW)
        with self.assertRaises(app.Refused):
            app.book(self.conn, visit(), START)
        self.assertEqual(self.counts(), (0, 0))

    def test_confirm_cancel_then_rebook(self):
        app.book(self.conn, visit(), NOW)
        item = app.change(self.conn, 1, "confirm", ADMIN, NOW)
        self.assertEqual((item["status"], item["administratorId"]), ("Confirmed", 1))
        with self.assertRaises(app.Refused):
            app.book(self.conn, visit(clientId=2), NOW)
        item = app.change(self.conn, 1, "cancel", OWNER, NOW)
        self.assertEqual(item["status"], "Cancelled")
        app.book(self.conn, visit(clientId=2), NOW)
        self.assertEqual(self.counts(), (2, 3))

    def test_decline_releases_time(self):
        app.book(self.conn, visit(), NOW)
        self.assertEqual(app.change(self.conn, 1, "decline", ADMIN, NOW)["status"], "Declined")
        app.book(self.conn, visit(clientId=2), NOW)
        self.assertEqual(self.counts(), (2, 3))

    def test_cancel_beats_outdated_confirmation(self):
        app.book(self.conn, visit(), NOW)
        app.change(self.conn, 1, "cancel", OWNER, NOW)
        with self.assertRaises(app.Refused):
            app.change(self.conn, 1, "confirm", ADMIN, NOW)
        self.assertEqual(app.get(self.conn, 1)["status"], "Cancelled")
        self.assertEqual(self.counts(), (1, 1))

    def test_only_owner_cancels_before_start(self):
        app.book(self.conn, visit(), NOW)
        with self.assertRaises(app.Refused) as error:
            app.change(self.conn, 1, "cancel", {"clientId": 2}, NOW)
        self.assertEqual(error.exception.code, 403)
        for event, body in (("cancel", OWNER), ("confirm", ADMIN)):
            with self.assertRaises(app.Refused):
                app.change(self.conn, 1, event, body, START)
        self.assertEqual(app.get(self.conn, 1)["status"], "Pending")

    def test_complete_requires_end(self):
        app.book(self.conn, visit(), NOW)
        app.change(self.conn, 1, "confirm", ADMIN, NOW)
        with self.assertRaises(app.Refused):
            app.change(self.conn, 1, "complete", ADMIN, START)
        result = app.change(self.conn, 1, "complete", ADMIN, END)
        self.assertEqual(result["status"], "Completed")

    def test_all_state_event_cells(self):
        expected = {
            "Pending": ("Confirmed", "Declined", "Cancelled", None, "Declined"),
            "Confirmed": (None, None, "Cancelled", "Completed", None),
            "Declined": (None,) * 5,
            "Cancelled": (None,) * 5,
            "Completed": (None,) * 5,
        }
        for state, outcomes in expected.items():
            for event, target in zip(("confirm", "decline", "cancel", "complete", "otherConfirmed"), outcomes):
                with self.subTest(state=state, event=event):
                    now = END if event == "complete" else NOW
                    if target is None:
                        with self.assertRaises(app.Refused):
                            app.next_state(state, event, now, START, END)
                    else:
                        self.assertEqual(app.next_state(state, event, now, START, END), target)

    def test_outbox_error_rolls_back_booking(self):
        self.conn.execute("""CREATE TRIGGER fail BEFORE INSERT ON outbox
            BEGIN SELECT RAISE(ABORT, 'test error'); END""")
        with self.assertRaises(IntegrityError):
            app.book(self.conn, visit(), NOW)
        self.assertEqual(self.counts(), (0, 0))

    def test_simultaneous_requests(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "test.db"
            with closing(db.connect(path)) as conn:
                db.initialize(conn, DAY)
            start_gate = Barrier(2, timeout=5)

            def attempt(client):
                with closing(db.connect(path)) as connection:
                    start_gate.wait()
                    return app.book(connection, visit(clientId=client), NOW)["status"]

            def decide(number):
                with closing(db.connect(path)) as connection:
                    start_gate.wait()
                    try:
                        return app.change(connection, number, "confirm", ADMIN, NOW)["status"]
                    except app.Refused as exc:
                        return str(exc.code)

            with ThreadPoolExecutor(max_workers=2) as pool:
                self.assertEqual(list(pool.map(attempt, [1, 2])), ["Pending", "Pending"])
                self.assertEqual(sorted(pool.map(decide, [1, 2])), ["409", "Confirmed"])
            with closing(db.connect(path)) as conn:
                states = [app.get(conn, n)["status"] for n in (1, 2)]
                self.assertEqual(sorted(states), ["Confirmed", "Declined"])
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM outbox").fetchone()[0], 4)
