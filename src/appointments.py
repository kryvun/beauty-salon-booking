from datetime import datetime, timedelta


class Refused(Exception):
    def __init__(self, message, code=409):
        super().__init__(message)
        self.code = code


TRANSITIONS = {
    (None, "book"): "Pending",
    ("Pending", "confirm"): "Confirmed",
    ("Pending", "decline"): "Declined",
    ("Pending", "otherConfirmed"): "Declined",
    ("Pending", "cancel"): "Cancelled",
    ("Confirmed", "cancel"): "Cancelled",
    ("Confirmed", "complete"): "Completed",
}


def next_state(state, event, now, start, end):
    target = TRANSITIONS.get((state, event))
    if target is None:
        raise Refused(f"Подія {event} недоступна у стані {state}.")
    if event in ("book", "cancel", "confirm") and now >= start:
        raise Refused("Час початку візиту вже настав.")
    if event == "complete" and now < end:
        raise Refused("Час візиту ще не закінчився.")
    return target


def required_id(body, key):
    value = body.get(key)
    if type(value) is not int or not 0 < value < 2**63:
        raise Refused(f"Поле {key} має містити додатне ціле число.", 400)
    return value


def row(db, sql, *args):
    result = db.execute(sql, args).fetchone()
    if result is None:
        raise Refused("Не знайдено даних за вказаним ідентифікатором.", 404)
    return result


def get(db, appointment_id):
    return dict(row(db, """SELECT id, client_id AS clientId, shift_id AS shiftId,
        service_id AS serviceId, starts_at AS startsAt, status,
        administrator_id AS administratorId FROM appointments WHERE id=?""",
        appointment_id))


def notify(db, appointment):
    email = row(db, "SELECT email FROM clients WHERE id=?", appointment["clientId"])["email"]
    message = f"Запис №{appointment['id']} на {appointment['startsAt']} — {appointment['status']}"
    db.execute("INSERT INTO outbox (appointment_id, recipient, message) VALUES (?, ?, ?)",
               (appointment["id"], email, message))


def overlaps(db, specialist, start, end, status):
    return db.execute("""
        SELECT a.id, a.status FROM appointments a
        JOIN shifts sh ON sh.id = a.shift_id
        JOIN services s ON s.id = a.service_id
        WHERE sh.specialist_id = ? AND a.status = ?
          AND datetime(a.starts_at) < datetime(?)
          AND datetime(?) < datetime(a.starts_at, '+' || s.duration_minutes || ' minutes')
        ORDER BY a.id
    """, (specialist, status, end.isoformat(), start.isoformat())).fetchall()


def check_free(db, specialist, start, end):
    if overlaps(db, specialist, start, end, "Confirmed"):
        raise Refused("Майстер уже має підтверджений запис на цей час.")


def book(db, body, now=None):
    client = required_id(body, "clientId")
    shift = required_id(body, "shiftId")
    service = required_id(body, "serviceId")
    value = body.get("startsAt")
    try:
        start = datetime.strptime(value, "%Y-%m-%dT%H:%M")
        if start.isoformat(timespec="minutes") != value:
            raise ValueError
    except (TypeError, ValueError):
        raise Refused("Вкажіть startsAt у форматі YYYY-MM-DDTHH:MM.", 400) from None

    with db:
        db.execute("BEGIN IMMEDIATE")
        row(db, "SELECT id FROM clients WHERE id=?", client)
        work = row(db, "SELECT * FROM shifts WHERE id=?", shift)
        minutes = row(db, "SELECT duration_minutes FROM services WHERE id=?", service)[0]
        specialist = work["specialist_id"]
        if not db.execute("SELECT 1 FROM specialist_services WHERE specialist_id=? AND service_id=?",
                          (specialist, service)).fetchone():
            raise Refused("Майстер не надає цієї послуги.")
        if not work["starts_at"] <= value < work["ends_at"]:
            raise Refused("Візит виходить за межі зміни.")
        end = start + timedelta(minutes=minutes)
        if end > datetime.fromisoformat(work["ends_at"]):
            raise Refused("Візит виходить за межі зміни.")
        status = next_state(None, "book", now or datetime.now(), start, end)
        check_free(db, specialist, start, end)
        saved = db.execute("""INSERT INTO appointments
            (client_id, shift_id, service_id, starts_at, status)
            VALUES (?, ?, ?, ?, ?)""", (client, shift, service, value, status))
        appointment = get(db, saved.lastrowid)
        notify(db, appointment)
        return appointment


def change(db, appointment_id, event, body, now=None):
    with db:
        db.execute("BEGIN IMMEDIATE")
        current = get(db, appointment_id)
        reviewer = current["administratorId"]
        if event not in ("confirm", "decline", "complete", "cancel"):
            raise Refused("Невідома дія.", 400)
        if event == "cancel":
            if required_id(body, "clientId") != current["clientId"]:
                raise Refused("Можна скасувати лише власний запис.", 403)
        else:
            admin = required_id(body, "administratorId")
            row(db, "SELECT id FROM administrators WHERE id=?", admin)
            if event in ("confirm", "decline"):
                reviewer = admin
        start = datetime.fromisoformat(current["startsAt"])
        duration = row(db, "SELECT duration_minutes FROM services WHERE id=?",
                       current["serviceId"])[0]
        end = start + timedelta(minutes=duration)
        now = now or datetime.now()
        status = next_state(current["status"], event, now, start, end)
        if event == "confirm":
            specialist = row(db, "SELECT specialist_id FROM shifts WHERE id=?",
                             current["shiftId"])[0]
            check_free(db, specialist, start, end)
        db.execute("UPDATE appointments SET status=?, administrator_id=? WHERE id=?",
                   (status, reviewer, appointment_id))
        result = get(db, appointment_id)
        if event in ("confirm", "decline"):
            notify(db, result)
        if event == "confirm":
            for other in overlaps(db, specialist, start, end, "Pending"):
                target = next_state(other["status"], "otherConfirmed", now, start, end)
                db.execute("UPDATE appointments SET status=?, administrator_id=? WHERE id=?",
                           (target, reviewer, other["id"]))
                notify(db, get(db, other["id"]))
        return result
