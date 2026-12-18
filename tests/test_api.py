import json
import sys
import unittest
from contextlib import contextmanager
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import api


@contextmanager
def running(path):
    with api.server(path, port=0) as server:
        worker = Thread(target=server.serve_forever, args=(0.03,), daemon=True)
        worker.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            worker.join()


def request(port, method, path, body=None):
    conn = HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request(method, path, body, {"Content-Type": "application/json"})
        response = conn.getresponse()
        return response.status, json.load(response)
    finally:
        conn.close()


class ApiTest(unittest.TestCase):
    def test_book_conflict_and_restart(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.sqlite3"
            with running(path) as port:
                code, shifts = request(port, "GET", "/shifts")
                self.assertEqual(code, 200)
                day = shifts[0]["startsAt"][:10]
                body = {"clientId": 1, "serviceId": 1, "shiftId": 1, "startsAt": day+"T10:00"}
                code, stored = request(port, "POST", "/appointments", json.dumps(body))
                self.assertEqual((code, stored["status"]), (201, "Pending"))
                body.update(clientId=2)
                self.assertEqual(request(port, "POST", "/appointments", json.dumps(body))[0], 201)
                self.assertEqual(len(request(port, "GET", "/appointments")[1]), 2)
                code, chosen = request(port, "POST", "/appointments/1/confirm", '{"administratorId":1}')
                self.assertEqual((code, chosen["status"]), (200, "Confirmed"))
                body.update(startsAt=day+"T10:30")
                code, msg = request(port, "POST", "/appointments", json.dumps(body))
                self.assertEqual(code, 409)
                self.assertIn("підтверджений", msg["error"])
            with running(path) as port:
                self.assertEqual(request(port, "GET", "/appointments/1"), (200, chosen))
                self.assertEqual(request(port, "GET", "/appointments/2")[1]["status"], "Declined")
                self.assertEqual(request(port, "GET", "/appointments/3")[0], 404)

    def test_invalid_input(self):
        with TemporaryDirectory() as tmp, running(Path(tmp) / "db") as port:
            for body in ("{", "[]", "{}", "null"):
                self.assertEqual(request(port, "POST", "/appointments", body)[0], 400)
            self.assertEqual(request(port, "GET", "/unknown")[0], 404)
