# 🧭 Навигатор проекта и статус разработки АИС «SoftCycle»

![Статус проекта](https://img.shields.io/badge/Статус_разработки-100%25_Выполнено-success?style=for-the-badge)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-5.1-092E20?style=for-the-badge&logo=django&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?style=for-the-badge&logo=docker&logoColor=white)

> [!IMPORTANT]
> **Тема курсовой работы:** *«Системный инжиниринг информационной системы учета лицензий и жизненного цикла программного обеспечения предприятия»* (направление `09.04.02 Информационные системы и технологии`, магистратура).
> Все задачи (`TASK_01` – `TASK_06`) **реализованы в коде, покрыты тестами и синхронизированы с методическими указаниями**.

---

## 📊 Сводная матрица выполнения задач (Backlog & DoD)

| Код задачи | Наименование модуля и задачи | Целевой пакет | Статус | Тесты |
|:---:|---|---|:---:|:---:|
| [**TASK 01**](tasks/TASK_01_CORE_AND_AUTH.md) | Модуль ядра, оргструктуры, RBAC (4 роли) и неизменяемого журнала аудита ЖЦ | `apps.core` | ✅ **ВЫПОЛНЕНО** | `3/3 OK` |
| [**TASK 02**](tasks/TASK_02_CATALOG_AND_ASSETS.md) | Справочники вендоров, категорий, реестр ПО Минцифры и рабочие станции | `apps.catalog` | ✅ **ВЫПОЛНЕНО** | `2/2 OK` |
| [**TASK 03**](tasks/TASK_03_LICENSES_LIFECYCLE.md) | Договоры поставки, лицензии и конечный автомат жизненного цикла (FSM) | `apps.licenses` | ✅ **ВЫПОЛНЕНО** | `2/2 OK` |
| [**TASK 04**](tasks/TASK_04_INSTALLATIONS_COMPLIANCE.md) | Инсталляции ПО, контроль квот (Compliance), рехарвестинг и workflow заявок | `apps.licenses` | ✅ **ВЫПОЛНЕНО** | `2/2 OK` |
| [**TASK 05**](tasks/TASK_05_DASHBOARD_AND_REPORTS.md) | Дашборд (Chart.js), генерация Excel/PDF, экономика (п. 3.6) и `seed_demo_data` | `apps.reports` | ✅ **ВЫПОЛНЕНО** | `5/5 OK` |
| [**TASK 06**](tasks/TASK_06_INVENTORY_AGENT_API.md) | REST API приема телеметрии и CLI Python-агент инвентаризации ПК | `scripts/` + API | ✅ **ВЫПОЛНЕНО** | `1/1 OK` |

### Чек-лист готовности проекта
- [x] Спроектирована трехзвенная архитектура (`Веб-клиент` ↔ `Django/Gunicorn` ↔ `PostgreSQL 16`).
- [x] Реализованы 12 доменных таблиц реляционной БД (2 материальные, 10 информационных) и системные таблицы RBAC (`auth_user`, `auth_group`).
- [x] Реализована подсистема аутентификации и разграничения доступа RBAC для 4 категорий пользователей (`ADMIN`, `IT_ASSET_MANAGER`, `FINANCE_MANAGER`, `EMPLOYEE`).
- [x] Реализован конечный автомат (FSM) из 7 этапов жизненного цикла ПО с транзакционной блокировкой квот и автоматическим аудитом в `LifecycleLog`.
- [x] Реализованы 7 функций обработки данных (квоты, мониторинг сроков, рехарвестинг, полный workflow заявок, прогноз бюджета, телеметрия, экономика).
- [x] Реализована выгрузка ведомостей в `.xlsx` (2 листа: реестр лицензий и нарушения Compliance) и печатной формы Акта ввода в `.pdf`.
- [x] Реализован интерактивный модуль оценки экономического эффекта по формуле `(1.1)` методички.

---

## 🗺️ Граф зависимостей модулей и задач (Mermaid)

```mermaid
flowchart LR
    T1["✅ TASK 01: apps.core<br/>Department, Employee, RBAC, LifecycleLog"]
    T2["✅ TASK 02: apps.catalog<br/>Vendor, SoftwareProduct, Workstation"]
    T3["✅ TASK 03: apps.licenses (FSM)<br/>Contract, License, Stage Transitions"]
    T4["✅ TASK 04: apps.licenses (Compliance)<br/>Installation, Reharvesting, Request Workflow"]
    T5["✅ TASK 05: apps.reports<br/>Dashboard, XLSX/PDF, Economics 3.6"]
    T6["✅ TASK 06: Inventory Agent<br/>POST /api/v1/inventory/report/"]

    T1 --> T2
    T1 --> T3
    T2 --> T3
    T3 --> T4
    T4 --> T5
    T4 --> T6
```

---

## 📚 Реестр проектной документации

1. **[01_SYSTEM_ARCHITECTURE.md](01_SYSTEM_ARCHITECTURE.md)** — Трехзвенная архитектура, RBAC-модель, диаграмма компонентов, граф переходов жизненного цикла ПО (`stateDiagram-v2`), диаграмма последовательности (`sequenceDiagram`) и карта навигации интерфейса (п. 3.5 методички).
2. **[02_DATABASE_SCHEMA_AND_ENTITIES.md](02_DATABASE_SCHEMA_AND_ENTITIES.md)** — Классификация сущностей по п. 3.3 методички и полная ER-диаграмма базы данных (`erDiagram`).
3. **[03_TECHNICAL_SPECIFICATION_GOST.md](03_TECHNICAL_SPECIFICATION_GOST.md)** — Техническое задание по ГОСТ 34.602-89 (Прил. А методички), ролевая схема бизнес-процессов (по аналогии с рис. 3.1) и требования к аппаратно-программной инфраструктуре (п. 3.4).
4. **[04_COURSEWORK_MAPPING.md](04_COURSEWORK_MAPPING.md)** — Таблица трассировки разделов пояснительной записки курсовой работы и исходного кода проекта.