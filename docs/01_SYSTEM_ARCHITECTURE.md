# 🏗️ Системная архитектура АИС «SoftCycle»

> [!NOTE]
> В соответствии с Приложением А методических указаний система спроектирована по **трехзвенной клиент-серверной архитектуре**, в которой клиентским звеном выступает стандартный веб-браузер, связующим звеном — сервер приложений Django/Gunicorn, а звеном хранения данных — реляционная СУБД PostgreSQL 16.

---

## 1. Компонентная схема трехзвенной архитектуры (Mermaid)

```mermaid
flowchart TB
    subgraph Tier1["УРОВЕНЬ 1: Клиентское звено (Presentation Tier)"]
        Browser["🌐 Веб-браузер пользователя<br/>(Bootstrap 5 + Chart.js)"]
        Agent["💻 CLI Python-Агент инвентаризации<br/>(scripts/inventory_agent.py)"]
    end

    subgraph Tier2["УРОВЕНЬ 2: Сервер приложений (Application Tier — Docker: softcycle_web)"]
        Auth["🔐 Auth & RBAC Middleware/Decorators<br/>(ADMIN | IT_ASSET_MANAGER | FINANCE | EMPLOYEE)"]
        Router["🔀 Django URL Router & Views"]
        API["🔌 REST API Endpoint<br/>POST /api/v1/inventory/report/"]

        subgraph Services["Бизнес-логика (Domain Services)"]
            FSM["⚙️ Lifecycle FSM Service<br/>(transition_license_stage, refresh_expiring)"]
            Comp["🛡️ Compliance & Quota Service<br/>(allocate_license, request workflow)"]
            Reharv["♻️ Reharvesting Engine<br/>(execute_reharvesting)"]
            Rep["📊 Report & Economics Service<br/>(XLSX / PDF / Формула 1.1)"]
        end

        ORM["🗄️ Django 5.1 ORM"]
    end

    subgraph Tier3["УРОВЕНЬ 3: Сервер баз данных (Data Tier — Docker: softcycle_db)"]
        PG[("🐘 СУБД PostgreSQL 16<br/>12 доменных таблиц (3НФ) + Auth/RBAC")]
    end

    Browser -- "HTTP GET/POST + Session Cookie (Port 8000)" --> Auth
    Auth --> Router
    Agent -- "HTTP POST JSON + X-API-Token" --> API
    Router --> Services
    API --> Comp
    Services --> ORM
    ORM -- "TCP/IP psycopg3 (Port 5432)" --> PG
```

---

## 2. Конечный автомат жизненного цикла лицензии ПО (State Machine)

Управление жизненным циклом ПО реализовано в `apps/licenses/services.py` (`ALLOWED_STAGE_TRANSITIONS` и функция `transition_license_stage`). Каждый переход валидируется (включая блокировку вывода в `RESERVE`/`PLANNED`/`RETIRED` при наличии активных установок) и атомарно записывается в неизменяемый журнал `LifecycleLog` с указанием исполнителя (`actor`).

```mermaid
stateDiagram-v2
    [*] --> PLANNED : Регистрация потребности / заявки

    PLANNED --> PURCHASED : Заключение договора поставки
    PLANNED --> RETIRED : Отмена потребности

    PURCHASED --> RESERVE : Постановка лицензионных ключей на баланс
    PURCHASED --> ACTIVE : Прямой ввод в эксплуатацию

    RESERVE --> ACTIVE : Выдача лицензии на ПК (allocate_license)
    ACTIVE --> RESERVE : Рехарвестинг / Деактивация всех установок

    ACTIVE --> EXPIRING : Авто-контроль сроков (осталось <= 30 дней)
    RESERVE --> EXPIRING : Авто-контроль сроков (осталось <= 30 дней)

    EXPIRING --> ACTIVE : Продление подписки по новому договору
    EXPIRING --> EXPIRED : Срок действия истек (< 0 дней)
    ACTIVE --> EXPIRED : Срок действия истек
    RESERVE --> EXPIRED : Срок действия истек

    EXPIRED --> ACTIVE : Оплата продления / реактивация
    EXPIRED --> RETIRED : Акт списания ПО
    ACTIVE --> RETIRED : Вывод из эксплуатации (при 0 установок)
    RESERVE --> RETIRED : Вывод из эксплуатации (при 0 установок)

    RETIRED --> [*]
```

---

## 3. Диаграмма последовательности: Автоматическая инвентаризация и Compliance-контроль

```mermaid
sequenceDiagram
    autonumber
    actor Admin as Инженер SAM
    participant Agent as Python-Агент на ПК
    participant API as Django API (/api/v1/inventory/report/)
    participant Svc as ComplianceService
    participant DB as PostgreSQL 16

    Agent->>API: POST JSON (hostname, os_name, installed_software) + X-API-Token
    API->>API: Проверка X-API-Token (hmac.compare_digest) и валидация JSON/IP
    alt Неверный токен
        API-->>Agent: 401 Unauthorized
    else Токен валиден
        API->>DB: Создание или обновление Workstation (last_seen_at=now(), сохранение department)
        loop Для каждого уникального ПО в installed_software
            API->>DB: Поиск SoftwareProduct и активной Installation (select_for_update)
            alt Уже установлена и привязана лицензия
                API->>API: confirmed_installations += 1
            else Новая установка или ранее без лицензии (license=None)
                API->>Svc: Поиск свободной действующей лицензии (available_seats > 0)
                alt Есть свободная квота в пуле лицензий
                    Svc->>DB: Создание/привязка Installation (is_compliant=True)
                    Svc->>DB: Запись в LifecycleLog (RESERVE/UNLICENSED -> ACTIVE)
                else Свободных лицензий нет
                    API->>DB: Создание Installation (license=None, discovered_by_agent=True)
                    API->>DB: Запись в LifecycleLog (UNLICENSED_DETECTED)
                end
            end
        end
        API-->>Agent: 200 OK (confirmed, newly_allocated, unlicensed_detected, reconciled_removed)
    end
    Admin->>DB: Просмотр нарушений Compliance на Дашборде (после авторизации)
```

---

## 4. Ролевая модель доступа (RBAC — п. 4.6, 4.9 Приложения А)

| Роль (`Employee.Role`) | Доступные разделы | Управляющие действия |
|---|---|---|
| **Администратор ИС (`ADMIN`)** | Все разделы + `/admin/` | Полное управление справочниками, пользователями, лицензиями, заявками и отчетами |
| **Инженер по учету ПО (`IT_ASSET_MANAGER`)** | Дашборд, Лицензии, Инсталляции, Заявки, Экономика, Аудит, Экспорт | Выдача лицензий, переводы FSM ЖЦ, рехарвестинг, деактивация установок, проверка сроков, согласование/выдача по заявкам |
| **Финансовый аналитик (`FINANCE_MANAGER`)** | Дашборд, Лицензии (просмотр), Инсталляции (просмотр), Заявки, Экономика, Аудит, Экспорт | Расчет экономического эффекта (п. 3.6), выгрузка отчетов XLSX/PDF, согласование/отклонение заявок |
| **Сотрудник (`EMPLOYEE`)** | Персональный дашборд (`/`), Заявки на ПО (`/requests/`) | Просмотр закрепленных за ним ПК и установленного ПО, подача и отслеживание собственных заявок |

---

## 5. Организация программного интерфейса (Карта навигации для п. 3.5 методички)

```mermaid
flowchart TD
    Login["🔐 Вход в систему (/accounts/login/)"] --> Root["🖥️ АИС «SoftCycle» (Дашборд /)"]

    Root --> Nav1["📊 1. Аналитический дашборд (/)"]
    Root --> Nav2["🔑 2. Реестр лицензий и ЖЦ (/licenses/)"]
    Root --> Nav3["💻 3. Инсталляции и Compliance (/installations/)"]
    Root --> Nav4["📝 4. Заявки на ПО (/requests/)"]
    Root --> Nav5["💰 5. Экономический эффект п. 3.6 (/reports/economics/)"]
    Root --> Nav6["📜 6. Аудит событий ЖЦ (/reports/audit/)"]
    Root --> Nav7["📥 7. Экспорт отчетности, Админка и API"]

    Nav1 --> N1A["KPI-индикаторы и графики Chart.js / Личные ПК для Сотрудника"]
    Nav1 --> N1B["Кнопка запуска Рехарвестинга (/installations/reharvest/)"]

    Nav2 --> N2A["Фильтрация по этапу ЖЦ и Реестру РФ"]
    Nav2 --> N2B["Выдача лицензии на ПК (/licenses/allocate/) и Перевод FSM (/licenses/<id>/transition/)"]
    Nav2 --> N2C["Авто-контроль сроков ЖЦ (/licenses/refresh-expirations/)"]

    Nav3 --> N3A["Фильтры Compliance/Рехарвестинг и поиск"]
    Nav3 --> N3B["Привязка лицензии к нарушению (/installations/<id>/assign/) и Деактивация (/installations/<id>/deactivate/)"]

    Nav4 --> N4A["Подача заявки и Workflow (/requests/<id>/action/: Согласовать / Выдать / Отклонить)"]

    Nav7 --> N7A["Ведомость Compliance и нарушений (.xlsx)"]
    Nav7 --> N7B["Акт ввода ПО в эксплуатацию (.pdf)"]
    Nav7 --> N7C["Панель администратора (/admin/)"]
    Nav7 --> N7D["REST API телеметрии (/api/v1/inventory/report/)"]
```