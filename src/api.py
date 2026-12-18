import json
import re
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import appointments
import db


DATABASE = Path(__file__).resolve().parents[1] / "salon.sqlite3"


class Api(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def reply(self, code, content):
        data = json.dumps(content, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def read_body(self):
        size = int(self.headers.get("Content-Length", "0"))
        if not 0 < size <= 8192:
            raise ValueError
        data = json.loads(self.rfile.read(size))
        if not isinstance(data, dict):
            raise ValueError
        return data

    def route(self, conn):
        if self.command == "GET":
            if self.path == "/appointments":
                rows = conn.execute("""SELECT id, client_id AS clientId, shift_id AS shiftId,
                    service_id AS serviceId, starts_at AS startsAt, status,
                    administrator_id AS administratorId FROM appointments ORDER BY starts_at, id""")
                return 200, [dict(item) for item in rows]
            if self.path == "/shifts":
                shifts = conn.execute("""SELECT id, specialist_id AS specialistId,
                    starts_at AS startsAt, ends_at AS endsAt FROM shifts ORDER BY id""")
                return 200, [dict(s) for s in shifts]
            item = re.fullmatch(r"/appointments/([1-9][0-9]{0,17})", self.path)
            if item:
                return 200, appointments.get(conn, int(item[1]))
        if self.command == "POST":
            if self.path == "/appointments":
                return 201, appointments.book(conn, self.read_body())
            action = re.fullmatch(r"/appointments/([1-9][0-9]{0,17})/(confirm|decline|cancel|complete)", self.path)
            if action:
                return 200, appointments.change(conn, int(action[1]), action[2], self.read_body())
        return 404, {"error": "Адресу не знайдено."}

    def handle_request(self):
        try:
            with closing(db.connect(self.server.path)) as conn:
                code, result = self.route(conn)
        except appointments.Refused as exc:
            code, result = exc.code, {"error": str(exc)}
        except (ValueError, RecursionError):
            code, result = 400, {"error": "Передайте об’єкт JSON."}
        except sqlite3.Error:
            code, result = 503, {"error": "Не вдалося виконати операцію з базою даних."}
        self.reply(code, result)

    do_GET = do_POST = handle_request


def server(path=DATABASE, port=8077):
    with closing(db.connect(path)) as conn:
        db.initialize(conn)
    http = ThreadingHTTPServer(("127.0.0.1", port), Api)
    http.path = path
    return http


if __name__ == "__main__":
    with server() as http:
        print("Beauty salon booking   http://127.0.0.1:8077/shifts   Ctrl+C", flush=True)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass
