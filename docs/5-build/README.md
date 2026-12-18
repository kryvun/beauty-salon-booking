# Lab 5 — Build

## Що реалізовано

Основний сценарій [UC2 — Book Appointment](../1-requirements/) виконує `POST /appointments`. Сервер перевіряє клієнта, послугу, зміну та час, зберігає `Appointment` зі станом `Pending` і додає повідомлення до `outbox`. Адміністратор може підтвердити будь-яку з двох заявок на той самий час. Тоді інша переходить у `Declined`.

- [src/api.py](../../src/api.py) приймає HTTP-запити й повертає JSON.
- [src/appointments.py](../../src/appointments.py) перевіряє правила запису й переходи між станами.
- [src/db.py](../../src/db.py) створює таблиці SQLite та початкові дані.

## Запуск

Потрібен Python 3.10 або новіший. Усі модулі входять до стандартної бібліотеки. Команди виконуються з кореневої папки проєкту.

### Демонстрація

У Windows можна запустити [START.cmd](../../START.cmd). Він по черзі запускає демонстрацію й тести. Для окремої демонстрації достатньо однієї команди.

```powershell
python demo.py
```

[demo.py](../../demo.py) запускає локальний сервер із тимчасовою базою, надсилає запити й повторно відкриває базу. Після завершення тимчасові дані видаляються. Демонстрацію можна повторювати.

| Дія | Відповідь |
|---|---|
| Перший клієнт обирає стрижку на 10:00 | 201, №1 — Pending |
| Другий клієнт обирає укладку на 10:00 | 201, №2 — Pending |
| Адміністратор підтверджує №1 | 200, №1 — Confirmed |
| Другий клієнт перевіряє свою заявку | 200, №2 — Declined |
| Другий клієнт пробує записатися на 10:30 | 409, майстер зайнятий |
| Другий клієнт обирає 11:00 | 201, №3 — Pending |

Після повторного відкриття бази в ній залишаються три заявки й п’ять повідомлень. Три повідомлення стосуються подання заявок, ще два — рішення щодо першої та другої.

### Постійна база даних

У першому вікні PowerShell запустити сервер.

```powershell
python src/api.py
```

Під час першого запуску сервер створить `salon.sqlite3`. Зміни двох майстрів заплановано на день через тиждень після створення бази, з 09:00 до 18:00. Клієнти мають номери 1 та 2, адміністратор — 1. Обидва майстри виконують стрижку (послуга 1, 60 хв), а майстер 1 також виконує укладку (послуга 2, 30 хв).

### Успішний запит

У другому вікні PowerShell виконати команди на свіжій базі. Дата береться з розкладу.

```powershell
$base = "http://127.0.0.1:8077"
$shifts = Invoke-RestMethod "$base/shifts"
$day = $shifts[0].startsAt.Substring(0, 10)
$data = @{clientId=1; shiftId=1; serviceId=1; startsAt=$day+"T10:00"}
$one = Invoke-RestMethod "$base/appointments" -Method Post -ContentType "application/json" -Body ($data | ConvertTo-Json)
$one
```

Приклад відповіді `201 Created` для зміни 25 грудня 2026 року.

```json
{
  "id": 1,
  "clientId": 1,
  "shiftId": 1,
  "serviceId": 1,
  "startsAt": "2026-12-25T10:00",
  "status": "Pending",
  "administratorId": null
}
```

Подати другу заявку на той самий час, підтвердити першу й перевірити другу.

```powershell
$data.clientId = 2
$data.serviceId = 2
$two = Invoke-RestMethod "$base/appointments" -Method Post -ContentType "application/json" -Body ($data | ConvertTo-Json)
$two.status
Invoke-RestMethod "$base/appointments/$($one.id)/confirm" -Method Post -ContentType "application/json" -Body '{"administratorId":1}'
Invoke-RestMethod "$base/appointments/$($two.id)"
```

Обидві заявки спочатку мають стан `Pending`. Після підтвердження перша має стан `Confirmed`, друга — `Declined`. В обох `administratorId` дорівнює 1.

### Відхилений запит за розширенням 3a

```powershell
$data.startsAt = $day+"T10:30"
try {
    Invoke-RestMethod "$base/appointments" -Method Post -ContentType "application/json" -Body ($data | ConvertTo-Json)
} catch {
    [int]$_.Exception.Response.StatusCode
    $_.ErrorDetails.Message
}
Invoke-RestMethod "$base/appointments" | ConvertTo-Json
```

Сервер повертає `409 Conflict`.

```json
{"error": "Майстер уже має підтверджений запис на цей час."}
```

У списку залишаються лише дві заявки. Щоб перевірити збереження, зупинити сервер через `Ctrl+C` у першому вікні й знову виконати `python src/api.py`. У другому вікні повторити `Invoke-RestMethod "$base/appointments" | ConvertTo-Json`. Номери й стани залишаться без змін.

## Автомат станів у коді

Таблиця `TRANSITIONS` у [src/appointments.py](../../src/appointments.py) задає переходи для `Appointment`.

```python
TRANSITIONS = {
    (None, "book"): "Pending",
    ("Pending", "confirm"): "Confirmed",
    ("Pending", "decline"): "Declined",
    ("Pending", "otherConfirmed"): "Declined",
    ("Pending", "cancel"): "Cancelled",
    ("Confirmed", "cancel"): "Cancelled",
    ("Confirmed", "complete"): "Completed",
}
```

Функція `next_state` відхиляє пари, яких немає в таблиці, і перевіряє час візиту. Функція `change` перевіряє власника заявки або адміністратора. Під час підтвердження вона повторно перевіряє зайнятість та створює подію `otherConfirmed` для решти заявок із перетином.

| Операція | Дані |
|---|---|
| `GET /shifts` | Зміни майстрів |
| `GET /appointments`, `GET /appointments/{id}` | Список заявок або окрема заявка |
| `POST /appointments` | `clientId`, `shiftId`, `serviceId`, `startsAt` |
| `POST /appointments/{id}/confirm`, `/decline`, `/complete` | `administratorId` |
| `POST /appointments/{id}/cancel` | `clientId` власника |

## Тести

```powershell
python -m unittest discover -s tests -v
```

Результат перевірки на Python 3.12 — **18 тестів, усі пройшли**.

- [test_booking.py](../../tests/test_booking.py) перевіряє переходи, межі зміни, тривалість послуги та скасування. З `Pending` можна перейти в `Confirmed`, а з `Cancelled` підтвердити заявку вже неможливо.
- `test_simultaneous_requests` перевіряє дві одночасні спроби підтвердження. `test_confirmation_is_atomic` перевіряє відкат усіх змін, якщо не вдалося додати повідомлення про відхилення.
- [test_api.py](../../tests/test_api.py) надсилає HTTP-запити, перевіряє відмову 409 і повторно запускає сервер із тим самим файлом SQLite.

## Порівняння коду з моделями

| Модель | Місце в коді | Результат | Перевірка або рішення |
|---|---|---|---|
| [Lab 1](../1-requirements/) · UC2, кроки 4–5 | `appointments.py`, `book` і `notify` | Збіг (convergence) | Створюється одна заявка `Pending` із номером та одне повідомлення. |
| [Lab 1](../1-requirements/) · UC2, 3a | `appointments.py`, `check_free` | Збіг | Перетин із `Confirmed` спричиняє 409. Інші `Pending` дозволено. |
| [Lab 1](../1-requirements/) · UC1 | `api.py`, `GET /shifts` | Частково (divergence) | Сервер віддає зміни без готового списку вільних годин. Для UC2 достатньо перевірки конкретного часу. Підбір часу залишається для Web App. |
| [Lab 2](../2-structure/) · ERD | `db.py`, `SCHEMA` | Збіг | Є обидва ключі в `specialist_services`, необов’язкове поле `administrator_id` та п’ять станів в обмеженні `CHECK`. |
| [Lab 2](../2-structure/) · тривалість | `appointments.py`, `overlaps` | Збіг | Кінець візиту обчислюється за `duration_minutes`. У `appointments` немає копії часу завершення. |
| [Lab 3](../3-behavior/) · стани й події | `appointments.py`, `TRANSITIONS`, `next_state` | Збіг | Перевірено всі 25 пар стану й події в `test_all_state_event_cells`. |
| [Lab 3](../3-behavior/) · крок 6 | `appointments.py`, `notify` | Відсутнє (absence) | Зберігається лист у `outbox`. Реальний SMTP не підключено, щоб запуск не потребував поштових облікових даних. |
| [Lab 4](../4-architecture/) · Web App | `demo.py`, `request` | Відсутнє (absence) | Для повторюваної демонстрації запити надсилає скрипт. Вебінтерфейс залишається в моделі. |
| [Lab 4](../4-architecture/) · ADR-001 | `appointments.py`, `book` і `change` | Збіг | `BEGIN IMMEDIATE` охоплює перевірку та зміни заявок разом із записом повідомлень. |

## Висновок

Система дозволяє подати кілька заявок на один час і зберігає лише один підтверджений візит до конкретного майстра на цей проміжок. Перевірка враховує тривалість кожної послуги. Для локальної демонстрації використовуються тестові ідентифікатори без входу в обліковий запис. Вебінтерфейс і надсилання листів залишаються за межами реалізації.

[Lab 4](../4-architecture/) · [Опис системи](../../README.md)
