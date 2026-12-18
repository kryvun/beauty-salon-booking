# Лабораторна робота 2. Структура та дані

[Опис системи](../../README.md) · [Вимоги](../1-requirements/README.md)

## Діаграма класів

⟦Заміни навчальні назви й побудуй модель з принаймні 5 предметних класів. У кожному вкажи атрибути без технічних ID і зовнішніх ключів. Для кожного зв’язку вкажи назву та кратність з обох боків. Перелік станів додай окремо.⟧

```mermaid
classDiagram
    direction LR
    class EntityA {
        attributeA
    }
    class EntityB {
        attributeB
        status : EntityBStatus
    }
    class EntityBStatus {
        <<enumeration>>
        StateA
        StateB
        StateC
        StateD
    }
    EntityA "1" -- "0..*" EntityB : relation
    EntityB ..> EntityBStatus
```

## Схема бази даних (ERD)

⟦Перенеси класи до таблиць із первинними ключами. Укажи тип кожного стовпця, звір кратності. Для зв’язку багато-до-багатьох потрібна проміжна таблиця. Обчислювані значення не зберігай.⟧

```mermaid
erDiagram
    entities_a ||--o{ entities_b : relation
    entities_a {
        integer id PK
        text attribute_a
    }
    entities_b {
        integer id PK
        integer entity_a_id FK
        text attribute_b
        text status
    }
```

## Відповідність класів і таблиць

| У моделі класів | В ERD | Правило перетворення |
|---|---|---|
| ⟦Елемент 1⟧ | ⟦Відповідність⟧ | ⟦Правило⟧ |
| ⟦Елемент 2⟧ | ⟦Відповідність⟧ | ⟦Правило⟧ |
| ⟦Елемент 3⟧ | ⟦Відповідність⟧ | ⟦Правило⟧ |
| ⟦Елемент 4⟧ | ⟦Відповідність⟧ | ⟦Правило⟧ |

## Обмеження поза ключами

⟦Яке бізнес-правило неможливо забезпечити самими PK, FK та UNIQUE? Де і як воно перевірятиметься?⟧
