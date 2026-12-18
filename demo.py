import json
import sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
import api
import db


def request(base, path, data=None):
    body = json.dumps(data).encode() if data else None
    try:
        req = Request(base + path, body, {"Content-Type": "application/json"})
        response = urlopen(req, timeout=10)
    except HTTPError as error:
        response = error
    with response:
        result = json.load(response)
        if isinstance(result, dict) and "status" in result:
            print(f"HTTP {response.status}    №{result['id']}    {result['startsAt']}    {result['status']}")
        elif isinstance(result, dict):
            print(f"HTTP {response.status}    {result['error']}")
        return response.status, result


def check(expected, response):
    if response[0] != expected:
        raise RuntimeError(f"Очікувався код {expected}, надійшов {response[0]}.")


def demo():
    with TemporaryDirectory() as directory:
        path = Path(directory) / "demo.sqlite3"
        with api.server(path, port=0) as http:
            address = f"http://127.0.0.1:{http.server_port}"
            thread = Thread(target=http.serve_forever, daemon=True)
            thread.start()
            try:
                _, shifts = request(address, "/shifts")
                day = shifts[0]["startsAt"][:10]
                visit = dict(clientId=1, shiftId=1, serviceId=1, startsAt=day+"T10:00")
                print(f"\nBeauty salon booking   |   {day}\n")
                print("Перший клієнт обирає стрижку на 10:00, тривалість 60 хв")
                check(201, request(address, "/appointments", visit))
                second = dict(visit, clientId=2, serviceId=2)
                print("Другий клієнт обирає укладку на 10:00, тривалість 30 хв")
                check(201, request(address, "/appointments", second))
                print("Адміністратор підтверджує першу заявку")
                check(200, request(address, "/appointments/1/confirm", {"administratorId": 1}))
                print("Стан другої заявки")
                check(200, request(address, "/appointments/2"))
                print("Нова спроба на 10:30, коли майстер ще зайнятий")
                second["startsAt"] = day+"T10:30"
                check(409, request(address, "/appointments", second))
                print("Наступний візит можна почати об 11:00")
                second["startsAt"] = day+"T11:00"
                check(201, request(address, "/appointments", second))
            finally:
                http.shutdown()
                thread.join()
        with closing(db.connect(path)) as conn:
            print("\nЗаписи після повторного відкриття бази")
            for row in conn.execute("SELECT id, starts_at, status FROM appointments ORDER BY id"):
                print(*row)
            print("Повідомлень у черзі —", conn.execute("SELECT COUNT(*) FROM outbox").fetchone()[0])


if __name__ == "__main__":
    demo()
