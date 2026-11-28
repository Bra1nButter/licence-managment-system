# 🗄️ Информационное обеспечение и схема БД (п. 3.3 методических указаний)

> [!IMPORTANT]
> В соответствии с п. 3.3 методических указаний все 12 доменных сущностей базы данных АИС «SoftCycle» разделены на **материальные** (2 сущности) и **информационные** (10 сущностей), а информационные сущности классифицированы на **справочную**, **условно-постоянную** и **оперативную** информацию. Дополнительно используются стандартные таблицы аутентификации Django (`auth_user`, `auth_group`).

---

## 1. Схема классификации сущностей (Mermaid)

```mermaid
flowchart LR
    Root["Информационное обеспечение<br/>АИС «SoftCycle»"]

    Root --> Mat["Материальные сущности<br/>(Объекты и персонал)"]
    Root --> Inf["Информационные сущности<br/>(Документы, справочники, регистры)"]

    Mat --> M1["👤 Employee<br/>(Сотрудник)"]
    Mat --> M2["🖥️ Workstation<br/>(Рабочая станция / Сервер)"]

    Inf --> Ref["Справочная информация"]
    Inf --> Const["Условно-постоянная информация"]
    Inf --> Oper["Оперативная информация"]

    Ref --> R1["🏢 Department (Подразделения)"]
    Ref --> R2["🏭 Vendor (Вендоры ПО)"]
    Ref --> R3["📂 SoftwareCategory (Категории ПО)"]
    Ref --> R4["🏷️ LicenseType (Типы лицензий)"]

    Const --> C1["📦 SoftwareProduct (Каталог ПО)"]
    Const --> C2["📄 Contract (Договоры поставки)"]

    Oper --> O1["🔑 License (Лицензии и этап ЖЦ)"]
    Oper --> O2["💿 Installation (Инсталляции ПО)"]
    Oper --> O3["📝 SoftwareRequest (Заявки на ПО)"]
    Oper --> O4["📜 LifecycleLog (Журнал аудита ЖЦ)"]
```

---

## 2. Физическая ER-диаграмма базы данных PostgreSQL (Mermaid `erDiagram`)

```mermaid
erDiagram
    AUTH_USER ||--o| EMPLOYEE : "учетная_запись"
    DEPARTMENT ||--o{ EMPLOYEE : "включает"
    DEPARTMENT ||--o{ WORKSTATION : "эксплуатирует"
    EMPLOYEE ||--o{ WORKSTATION : "ответственный"
    EMPLOYEE ||--o{ LICENSE : "курирует"
    EMPLOYEE ||--o{ SOFTWARE_REQUEST : "подает"
    EMPLOYEE ||--o{ SOFTWARE_REQUEST : "рассматривает"
    EMPLOYEE ||--o{ LIFECYCLE_LOG : "выполняет"

    VENDOR ||--o{ SOFTWARE_PRODUCT : "разрабатывает"
    SOFTWARE_CATEGORY ||--o{ SOFTWARE_PRODUCT : "классифицирует"
    LICENSE_TYPE ||--o{ LICENSE : "определяет_схему"
    CONTRACT ||--o{ LICENSE : "основание_поставки"

    SOFTWARE_PRODUCT ||--o{ LICENSE : "лицензируется"
    SOFTWARE_PRODUCT ||--o{ INSTALLATION : "установлен"
    SOFTWARE_PRODUCT ||--o{ SOFTWARE_REQUEST : "запрашивается"

    WORKSTATION ||--o{ INSTALLATION : "содержит"
    WORKSTATION ||--o{ SOFTWARE_REQUEST : "целевой_ПК"
    LICENSE ||--o{ INSTALLATION : "обеспечивает_квоту"
    LICENSE ||--o{ SOFTWARE_REQUEST : "выделена_по_заявке"

    AUTH_USER {
        int id PK
        varchar username UK "Логин"
        boolean is_superuser "Суперпользователь"
        boolean is_active "Активен"
    }

    DEPARTMENT {
        bigint id PK
        varchar code UK "Код отдела"
        varchar name "Наименование"
        varchar manager_name "Руководитель"
    }

    EMPLOYEE {
        bigint id PK
        int user_id FK "NULL или auth_user"
        varchar personnel_number UK "Табельный номер"
        varchar full_name "ФИО"
        varchar email "Email"
        varchar position "Должность"
        bigint department_id FK
        varchar role "ADMIN | IT_ASSET_MANAGER | FINANCE_MANAGER | EMPLOYEE"
        varchar status "ACTIVE | DISMISSED"
        date hired_at "Дата приема"
        date dismissed_at "Дата увольнения"
    }

    WORKSTATION {
        bigint id PK
        varchar inventory_number UK "Инвентарный номер"
        varchar hostname UK "Сетевое имя"
        inet ip_address "IP-адрес"
        varchar device_type "PC | LAPTOP | SERVER | VM"
        varchar os_name "ОС"
        bigint department_id FK
        bigint employee_id FK
        varchar status "ACTIVE | REPAIR | DECOMMISSIONED"
        datetime last_seen_at "Отклик агента"
    }

    VENDOR {
        bigint id PK
        varchar name UK "Правообладатель"
        varchar country "Страна"
        varchar website "Сайт"
        varchar support_email "Email поддержки"
    }

    SOFTWARE_CATEGORY {
        bigint id PK
        varchar code UK "Код"
        varchar name "Категория"
    }

    LICENSE_TYPE {
        bigint id PK
        varchar code UK "Код"
        varchar name "Тип лицензии"
        boolean is_expirable "Срочная"
    }

    SOFTWARE_PRODUCT {
        bigint id PK
        varchar name "Название ПО"
        varchar version "Версия"
        bigint vendor_id FK
        bigint category_id FK
        boolean is_domestic_registry "Реестр Минцифры РФ"
        varchar registry_number "Номер в реестре"
        varchar criticality "LOW | MEDIUM | HIGH | CRITICAL"
    }

    CONTRACT {
        bigint id PK
        varchar contract_number UK "Номер договора"
        date signed_date "Дата подписания"
        varchar supplier_name "Поставщик"
        numeric total_amount "Сумма, руб."
        date valid_until "Действует до"
    }

    LICENSE {
        bigint id PK
        bigint software_product_id FK
        bigint license_type_id FK
        bigint contract_id FK
        varchar license_key "Лицензионный ключ"
        int total_seats "Квота мест"
        numeric unit_cost "Стоимость закупки"
        numeric annual_renewal_cost "Стоимость продления"
        date start_date "Дата начала"
        date expiration_date "Дата окончания"
        varchar lifecycle_stage "PLANNED..RETIRED"
        bigint responsible_id FK
        text notes "Примечания"
    }

    INSTALLATION {
        bigint id PK
        bigint workstation_id FK
        bigint software_product_id FK
        bigint license_id FK "NULL = Нарушение Compliance"
        date installed_at "Дата установки"
        date uninstalled_at "Дата удаления"
        boolean is_active "Активна"
        boolean discovered_by_agent "Найдена агентом"
    }

    SOFTWARE_REQUEST {
        bigint id PK
        bigint requester_id FK
        bigint workstation_id FK
        bigint software_product_id FK
        varchar request_type "NEW_INSTALL | RENEWAL"
        text justification "Обоснование"
        varchar status "NEW | APPROVED | FULFILLED | REJECTED"
        bigint allocated_license_id FK
        bigint reviewed_by_id FK
        datetime created_at "Дата подачи"
    }

    LIFECYCLE_LOG {
        bigint id PK
        varchar entity_type "License | Installation | SoftwareRequest"
        bigint entity_id "ID объекта"
        varchar entity_repr "Описание объекта"
        varchar previous_state "Старый этап"
        varchar new_state "Новый этап"
        bigint actor_id FK
        text comment "Причина перехода"
        datetime created_at "Время события"
    }
```

---

## 3. Сводная таблица характеристик сущностей (для вставки в п. 3.3 КР)

| Вид сущности | Категория информации | Таблица БД | Назначение и ключевые атрибуты |
|---|---|---|---|
| **Материальная** | Условно-постоянная | `core_employee` | Сотрудники предприятия (`personnel_number`, `full_name`, `department`, `role`, `status`, `user`) |
| **Материальная** | Условно-постоянная | `catalog_workstation` | Парк ПК и серверов (`inventory_number`, `hostname`, `ip_address`, `os_name`, `status`) |
| **Информационная** | Справочная | `core_department` | Подразделения организации (`code`, `name`, `manager_name`) |
| **Информационная** | Справочная | `catalog_vendor` | Правообладатели ПО (`name`, `country`, `website`, `support_email`) |
| **Информационная** | Справочная | `catalog_softwarecategory` | Классификатор категорий ПО (`code`, `name`) |
| **Информационная** | Справочная | `catalog_licensetype` | Модели лицензирования (`code`, `name`, `is_expirable`) |
| **Информационная** | Условно-постоянная | `catalog_softwareproduct` | Номенклатура ПО (`name`, `version`, `vendor`, `is_domestic_registry`, `registry_number`) |
| **Информационная** | Условно-постоянная | `licenses_contract` | Договоры поставки лицензий (`contract_number`, `signed_date`, `supplier_name`, `total_amount`) |
| **Информационная** | Оперативная | `licenses_license` | Пулы лицензий и этапы их ЖЦ (`license_key`, `total_seats`, `expiration_date`, `lifecycle_stage`) |
| **Информационная** | Оперативная | `licenses_installation` | Фактические установки ПО на ПК (`workstation`, `software_product`, `license`, `is_active`) |
| **Информационная** | Оперативная | `licenses_softwarerequest` | Заявки сотрудников на ПО (`requester`, `software_product`, `request_type`, `status`, `reviewed_by`) |
| **Информационная** | Оперативная | `core_lifecyclelog` | Неизменяемый журнал аудита ЖЦ (`entity_type`, `previous_state`, `new_state`, `actor`, `created_at`) |