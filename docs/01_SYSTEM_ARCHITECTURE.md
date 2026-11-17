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
        Router["🔀 Django URL Router & Views"]
        API["🔌 REST API Endpoint<br/>POST /api/v1/inventory/report/"]

        subgraph Services["Бизнес-логика (Domain Services)"]
            FSM["⚙️ Lifecycle FSM Service<br/>(transition_license_stage)"]
            Comp["🛡️ Compliance & Quota Service<br/>(allocate_license_to_workstation)"]
            Reharv["♻️ Reharvesting Engine<br/>(execute_reharvesting)"]
            Rep["📊 Report & Economics Service<br/>(XLSX / PDF / Формула 1.1)"]
        end

        ORM["🗄️ Django 5.1 ORM"]
    end

    subgraph Tier3["УРОВЕНЬ 3: Сервер баз данных (Data Tier — Docker: softcycle_db)"]
        PG[("🐘 СУБД PostgreSQL 16<br/>11 нормализованных таблиц (3НФ)")]
    end

    Browser -- "HTTP GET/POST (Port 8000)" --> Router
    Agent -- "HTTP POST JSON + X-API-Token" --> API
    Router --> Services
    API --> Comp
    Services --> ORM
    ORM -- "TCP/IP psycopg3 (Port 5432)" --> PG
```

---

## 2. Конечный автомат жизненного цикла лицензии ПО (State Machine)

Управление жизненным циклом ПО реализовано в `apps/licenses/services.py` (`ALLOWED_STAGE_TRANSITIONS` и функция `transition_license_stage`). Каждый переход валидируется и атомарно записывается в неизменяемый журнал `LifecycleLog`.

```mermaid
stateDiagram-v2
    [*] --> PLANNED : Регистрация потребности / заявки

    PLANNED --> PURCHASED : Заключение договора поставки
    PLANNED --> RETIRED : Отмена потребности

    PURCHASED --> RESERVE : Постановка лицензионных ключей на баланс
    PURCHASED --> ACTIVE : Прямой ввод в эксплуатацию

    RESERVE --> ACTIVE : Выдача лицензии на ПК (allocate_license)
    ACTIVE --> RESERVE : Рехарвестинг (возврат со списанного ПК / уволенного)

    ACTIVE --> EXPIRING : Авто-контроль сроков (осталось <= 30 дней)
    RESERVE --> EXPIRING : Авто-контроль сроков (осталось <= 30 дней)

    EXPIRING --> ACTIVE : Продление подписки по новому договору
    EXPIRING --> EXPIRED : Срок действия истек (< 0 дней)
    ACTIVE --> EXPIRED : Срок действия истек

    EXPIRED --> ACTIVE : Оплата продления / реактивация
    EXPIRED --> RETIRED : Акт списания ПО
    ACTIVE --> RETIRED : Вывод из эксплуатации
    RESERVE --> RETIRED : Вывод из эксплуатации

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
    API->>API: Проверка X-API-Token
    alt Неверный токен
        API-->>Agent: 401 Unauthorized
    else Токен валиден
        API->>DB: update_or_create(Workstation, last_seen_at=now())
        loop Для каждого обнаруженного ПО в installed_software
            API->>DB: Поиск SoftwareProduct и активной Installation
            alt Установка еще не зарегистрирована
                API->>Svc: Поиск свободной лицензии (available_seats > 0)
                alt Есть свободная квота в пуле лицензий
                    Svc->>DB: Создание Installation (is_compliant=True)
                    Svc->>DB: Запись в LifecycleLog (RESERVE -> ACTIVE)
                else Свободных лицензий нет!
                    API->>DB: Создание Installation (license=None, discovered_by_agent=True)
                    API->>DB: Запись в LifecycleLog (UNLICENSED_DETECTED)
                end
            end
        end
        API-->>Agent: 200 OK (confirmed, newly_allocated, unlicensed_detected)
    end
    Admin->>DB: Просмотр нарушений Compliance на Дашборде
```

---

## 4. Организация программного интерфейса (Карта навигации для п. 3.5 методички)

```mermaid
flowchart TD
    Root["🖥️ АИС «SoftCycle» (Главная панель / Дашборд)"]

    Root --> Nav1["📊 1. Аналитический дашборд (/)"]
    Root --> Nav2["🔑 2. Реестр лицензий и ЖЦ (/licenses/)"]
    Root --> Nav3["💻 3. Инсталляции и Compliance (/installations/)"]
    Root --> Nav4["📝 4. Заявки на ПО (/requests/)"]
    Root --> Nav5["💰 5. Экономический эффект п. 3.6 (/reports/economics/)"]
    Root --> Nav6["📜 6. Аудит событий ЖЦ (/reports/audit/)"]
    Root --> Nav7["📥 7. Экспорт отчетности и API"]

    Nav1 --> N1A["KPI-индикаторы и графики Chart.js"]
    Nav1 --> N1B["Кнопка запуска Рехарвестинга"]

    Nav2 --> N2A["Фильтрация по этапу ЖЦ и Реестру РФ"]
    Nav2 --> N2B["Перевод этапа ЖЦ (FSM)"]

    Nav7 --> N7A["Ведомость Compliance (.xlsx)"]
    Nav7 --> N7B["Акт ввода ПО в эксплуатацию (.pdf)"]
    Nav7 --> N7C["REST API телеметрии (/api/v1/inventory/report/)"]
```