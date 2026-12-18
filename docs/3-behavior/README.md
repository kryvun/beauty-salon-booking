# Lab 3 — Behavior

## Діаграма послідовності для UC2 — Book Appointment

```mermaid
sequenceDiagram
    actor C as Client
    participant W as Web App
    participant A as API
    participant D as Database
    participant E as Email Service
    C->>W: Послуга, зміна та час
    W->>A: POST /appointments
    alt 2a. Помилка формату
        A-->>W: 400, причина помилки
        W-->>C: Виправити дані
    else Формат правильний
        A->>D: Почати транзакцію, знайти клієнта, зміну та послугу
        D-->>A: Дані для перевірки або відсутній запис
        alt 2b або 2c. Візит неможливий
            A->>D: Скасувати транзакцію
            D-->>A: Змін немає
            A-->>W: 404 або 409, причина відмови
            W-->>C: Повідомлення про відмову
        else Час у межах зміни, майстер надає послугу
            A->>D: Знайти перетини з Confirmed у майстра
            D-->>A: Список збігів
            alt 3a. Є перетин
                A->>D: Скасувати транзакцію
                D-->>A: Змін немає
                A-->>W: 409, майстер зайнятий
                W-->>C: Обрати інший час
            else Підтверджених перетинів немає
                A->>D: Зберегти Pending і повідомлення в outbox
                alt 4a. Збій збереження
                    D-->>A: Помилка, зміни скасовано
                    A-->>W: 503, помилка збереження
                    W-->>C: Заявку не створено
                else Зміни збережено
                    D-->>A: Номер і стан заявки
                    A-->>W: 201, id та Pending
                    W-->>C: Номер заявки та Pending
                    A->>E: Передати повідомлення із черги
                    E-->>A: Результат надсилання
                    opt 6a. Помилка надсилання
                        Note over A,D: Лист чекає в outbox
                    end
                end
            end
        end
    end
```

| Крок [UC2](../1-requirements/) | Повідомлення |
|---|---|
| 1 | Client передає дані у Web App, який викликає `POST /appointments`. |
| 2, 2a–2c | API перевіряє формат, запитує дані в Database та перевіряє можливість візиту. Коди відмови — 400, 404 або 409. |
| 3, 3a | API шукає перетини з `Confirmed`. За наявності збігу повертає 409. |
| 4, 4a | Database зберігає заявку та повідомлення разом. У разі збою API повертає 503. |
| 5 | Web App отримує 201 та показує клієнту номер заявки й стан `Pending`. |
| 6, 6a | API передає лист до Email Service. У разі недоступності сервісу заявка зберігається, а лист чекає на повторну спробу. |

## Автомат станів Appointment

```mermaid
stateDiagram-v2
    [*] --> Pending : book [valid and free] / enqueue receipt
    Pending --> Confirmed : confirm [before start and free] / notify and resolve overlaps
    Pending --> Declined : decline / notify
    Pending --> Declined : otherConfirmed [overlap] / notify
    Pending --> Cancelled : cancel [owner and before start]
    Confirmed --> Cancelled : cancel [owner and before start] / release time
    Confirmed --> Completed : complete [at or after finish]
    Cancelled --> [*]
    Declined --> [*]
    Completed --> [*]
```

`free` означає, що в цього майстра немає підтвердженого візиту на обраний проміжок. `notify` додає повідомлення в чергу. Подія `otherConfirmed` виникає всередині системи, коли адміністратор підтверджує іншу заявку, що перетинається з поточною у того самого майстра.

## Таблиця станів і подій

| Стан | confirm | decline | cancel | complete | otherConfirmed |
|---|---|---|---|---|---|
| Pending | Confirmed¹ | Declined | Cancelled² | reject | Declined³ |
| Confirmed | reject | reject | Cancelled² | Completed⁴ | n/a |
| Declined | reject | reject | reject | reject | n/a |
| Cancelled | reject | reject | reject | reject | n/a |
| Completed | reject | reject | reject | reject | n/a |

1. Адміністратор підтверджує заявку до початку, якщо час вільний. Інші заявки, які перетинаються з підтвердженою, обробляються в тій самій транзакції.
2. Скасувати заявку до початку візиту може тільки її власник. Скасування підтвердженого візиту звільняє час.
3. Система відхиляє лише ті заявки `Pending`, у яких є перетин із щойно підтвердженим візитом у того самого майстра.
4. Адміністратор завершує візит, коли настав або минув час закінчення послуги.

`reject` означає відмову без зміни стану. Така сама відповідь діє, коли умова переходу не виконана. `n/a` означає, що система створює подію `otherConfirmed` тільки для `Pending`. Подія `book` створює нову заявку, тому її немає в таблиці.

## Що показала перевірка

| Клітинка | Проблема | Рішення |
|---|---|---|
| Pending × otherConfirmed | Якщо залишити другу заявку в очікуванні, клієнт чекатиме відповіді на вже зайнятий час. | Перевести її в `Declined` і додати повідомлення в чергу. |
| Cancelled × confirm | Адміністратор міг відкрити список раніше, ніж клієнт скасував заявку. | Перед зміною знову прочитати стан у транзакції. Для `Cancelled` відхилити підтвердження. |
| Confirmed × cancel | Після скасування може бути незрозуміло, кому тепер належить час. | Звільнити час. Уже відхилені заявки залишаються в `Declined`, клієнти можуть подати нові. |

[Lab 2](../2-structure/) · [Lab 4](../4-architecture/)
