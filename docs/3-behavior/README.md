# Лабораторна робота 3. Поведінка

[Вимоги](../1-requirements/README.md) · [Класи та дані](../2-structure/README.md)

## Діаграма послідовності. ⟦UC та назва цілі⟧

⟦Заміни заготовку повідомленнями свого сценарію. Перевір порядок кроків, відповіді на синхронні запити й принаймні одне розширення. Назви учасників знадобляться в роботі 4.⟧

```mermaid
sequenceDiagram
    actor R1 as Role One
    participant Client
    participant Service
    R1->>Client: request
    Client->>Service: operation
    alt condition
        Service-->>Client: result
        Client-->>R1: outcome
    else other condition
        Service-->>Client: refusal
        Client-->>R1: reason
    end
```

| Крок або розширення | Повідомлення на діаграмі |
|---|---|
| ⟦Кроки⟧ | ⟦Виклики й відповіді⟧ |
| ⟦Розширення⟧ | ⟦Гілка і результат⟧ |

## Автомат станів. ⟦Назва об’єкта⟧

⟦Звір назви з переліком станів у роботі 2. Підписи переходів мають вигляд trigger [guard] / effect. Потрібна хоча б одна умова. Перевір досяжність станів і виходи з кожного незавершального стану.⟧

```mermaid
stateDiagram-v2
    [*] --> StateA : create
    StateA --> StateB : eventOne [condition] / effect
    StateA --> StateC : eventTwo
    StateB --> StateD : eventThree
    StateC --> [*]
    StateD --> [*]
```

## Таблиця станів і подій

⟦Додай всі стани й усі події, крім створення. Для кожної пари зафіксуй перехід з умовою та наслідком, reject, ignore або n/a. Для n/a поясни, чому подія неможлива.⟧

| Стан / подія | eventOne | eventTwo | eventThree |
|---|---|---|---|
| StateA | ⟦…⟧ | ⟦…⟧ | ⟦…⟧ |
| StateB | ⟦…⟧ | ⟦…⟧ | ⟦…⟧ |
| StateC | ⟦…⟧ | ⟦…⟧ | ⟦…⟧ |
| StateD | ⟦…⟧ | ⟦…⟧ | ⟦…⟧ |

## Що показала перевірка

| Клітинка | Спостереження | Рішення та відповідна зміна в моделі |
|---|---|---|
| ⟦Стан × подія⟧ | ⟦Ризик або пропущена вимога⟧ | ⟦Що вирішено і чому⟧ |
