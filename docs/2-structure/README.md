# Lab 2 — Structure

## Діаграма класів

```mermaid
classDiagram
    direction TB
    class Client {
        name
        email
    }
    class Administrator {
        name
    }
    class Specialist {
        name
    }
    class Service {
        name
        durationMinutes
    }
    class Shift {
        startsAt
        endsAt
    }
    class Appointment {
        startsAt
        status : AppointmentStatus
    }
    class AppointmentStatus {
        <<enumeration>>
        Pending
        Confirmed
        Declined
        Cancelled
        Completed
    }
    Specialist "0..*" -- "0..*" Service : offers
    Specialist "1" -- "0..*" Shift : works
    Client "1" -- "0..*" Appointment : requests
    Administrator "0..1" -- "0..*" Appointment : reviews
    Shift "1" -- "0..*" Appointment : covers
    Service "1" -- "0..*" Appointment : defines
    Appointment ..> AppointmentStatus : uses
```

Одна заявка стосується однієї послуги й однієї зміни. Зміна визначає майстра. У заявки може ще не бути адміністратора, тому біля `Administrator` стоїть `0..1`. Після розгляду в заявці зберігається інформація про того, хто прийняв рішення.

Час завершення візиту дорівнює `Appointment.startsAt + Service.durationMinutes`. Для розрахунку використовується тривалість послуги з довідника. У межах прикладу тривалість послуг і розклад сталі.

## Схема бази даних (ERD)

```mermaid
erDiagram
    specialists ||--o{ specialist_services : offers
    services ||--o{ specialist_services : includes
    specialists ||--o{ shifts : works
    clients ||--o{ appointments : requests
    administrators |o--o{ appointments : reviews
    shifts ||--o{ appointments : covers
    services ||--o{ appointments : defines
    appointments ||--o{ outbox : generates

    clients {
        INTEGER id PK
        TEXT name
        TEXT email UK
    }
    administrators {
        INTEGER id PK
        TEXT name
    }
    specialists {
        INTEGER id PK
        TEXT name
    }
    services {
        INTEGER id PK
        TEXT name
        INTEGER duration_minutes
    }
    specialist_services {
        INTEGER specialist_id PK, FK
        INTEGER service_id PK, FK
    }
    shifts {
        INTEGER id PK
        INTEGER specialist_id FK
        TEXT starts_at
        TEXT ends_at
    }
    appointments {
        INTEGER id PK
        INTEGER client_id FK
        INTEGER shift_id FK
        INTEGER service_id FK
        INTEGER administrator_id FK "nullable"
        TEXT starts_at
        TEXT status
    }
    outbox {
        INTEGER id PK
        INTEGER appointment_id FK
        TEXT recipient
        TEXT message
        TEXT sent_at "nullable"
    }
```

Дата й час зберігаються в місцевому часі салону у форматі `YYYY-MM-DDTHH:MM`. Поле `shifts.ends_at` задає кінець робочої зміни. Кінець окремого візиту обчислюється за потреби.

## Відповідність класів і таблиць

| Елемент моделі | У базі даних | Правило |
|---|---|---|
| Client, Administrator, Specialist, Service, Shift, Appointment | `clients`, `administrators`, `specialists`, `services`, `shifts`, `appointments` | Для кожного класу створено таблицю з первинним ключем `id`. |
| Client — Appointment | `appointments.client_id` | Для зв’язку «один до багатьох» зовнішній ключ зберігається в кожній заявці. |
| Administrator — Appointment | `appointments.administrator_id` | Зв’язок необов’язковий. До розгляду в полі зберігається `NULL`. |
| Specialist — Shift — Appointment | `shifts.specialist_id` та `appointments.shift_id` | Два зв’язки «один до багатьох» дають змогу визначити майстра за зміною. |
| Service — Appointment | `appointments.service_id` | Обов’язковий зовнішній ключ визначає послугу та її тривалість. |
| Specialist — Service | `specialist_services` | Зв’язок «багато до багатьох» утворює окрему таблицю зі складеним ключем. |
| AppointmentStatus | `appointments.status` | Обмеження `CHECK` допускає п’ять станів із переліку. |

`outbox` — технічна таблиця для повідомлень із кроку 4 [UC2](../1-requirements/). Вона зберігає адресу й текст на момент створення повідомлення. Значення `NULL` у `sent_at` означає, що відправлення ще не зафіксовано.

## Обмеження поза ключами

Два візити до одного майстра перетинаються, коли `початок A < кінець B` і `початок B < кінець A`. Унікальний ключ за початком заборонив би дві заявки на 10:00, хоча це дозволено. Водночас він пропустив би стрижку з 10:00 до 11:00 й укладку з 10:30 до 11:00.

У [appointments.py](../../src/appointments.py) функція `check_free` шукає перетини лише з `Confirmed`. Перевірка виконується під час подання й підтвердження в одній транзакції зі змінами. Візит рівно об 11:00 дозволено, якщо попередній закінчився об 11:00.

[Lab 1](../1-requirements/) · [Lab 3](../3-behavior/)
