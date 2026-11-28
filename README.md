# АИС «SoftCycle» — Информационная система учета лицензий и жизненного цикла ПО предприятия

Проект выполнен в рамках курсовой работы по дисциплине **«Инженерия информационных систем»** (направление подготовки `09.04.02 Информационные системы и технологии`, магистратура).

**Тема:** *«Системный инжиниринг информационной системы учета лицензий и жизненного цикла программного обеспечения предприятия»*.

---

## Технологический стек
- **Backend:** Python 3.12, Django 5.1, Gunicorn
- **База данных:** PostgreSQL 16 (поддерживается локальный запуск на SQLite через `USE_SQLITE=1`)
- **Frontend:** HTML5, Bootstrap 5, Chart.js
- **Отчетность:** OpenPyXL (`.xlsx`), ReportLab (`.pdf`)
- **Инфраструктура:** Docker, Docker Compose

---

## Структура репозитория

~~~text
licence-managment-system/
├── config/                 # Настройки проекта Django (settings, urls, wsgi)
├── apps/
│   ├── core/               # Подразделения, сотрудники, RBAC-роли и декораторы, журнал аудита ЖЦ
│   ├── catalog/            # Справочники вендоров, категорий, реестр ПО и рабочие станции
│   ├── licenses/           # Договоры, лицензии, FSM ЖЦ, инсталляции, заявки, API и check_license_expirations
│   └── reports/            # Дашборд, генерация Excel/PDF, расчет экономического эффекта п. 3.6
├── docs/                   # Проектная документация и ТЗ по ГОСТ 34.602-89 / ГОСТ 34.201-89
│   ├── 00_INDEX_AND_AGENT_GUIDE.md
│   ├── 01_SYSTEM_ARCHITECTURE.md
│   ├── 02_DATABASE_SCHEMA_AND_ENTITIES.md
│   ├── 03_TECHNICAL_SPECIFICATION_GOST.md
│   ├── 04_COURSEWORK_MAPPING.md
│   └── tasks/              # Атомарные спецификации модулей (TASK_01 .. TASK_06)
├── scripts/                # Автономный CLI-агент инвентаризации ПК (inventory_agent.py)
├── templates/              # HTML-шаблоны интерфейса, аутентификации и 403
├── Dockerfile
├── docker-compose.yml
├── entrypoint.sh
├── manage.py
└── requirements.txt
~~~

---

## Быстрый старт (Docker)

1. Создайте `.env` из примера (при необходимости):
   ~~~bash
   cp .env.example .env
   ~~~
2. Соберите и запустите контейнеры PostgreSQL и Django:
   ~~~bash
   docker compose up --build -d
   ~~~
3. Наполните БД демонстрационными данными и учетными записями RBAC:
   ~~~bash
   docker compose exec web python manage.py seed_demo_data
   ~~~
4. Откройте систему в браузере:
   - Веб-интерфейс и вход: `http://localhost:8000/accounts/login/`
   - Проверка здоровья: `http://localhost:8000/health/`
   - Панель администратора: `http://localhost:8000/admin/`

### Учетные записи RBAC (`seed_demo_data`)
- `admin` / `admin123` — Администратор ИС (`ADMIN`)
- `sam_engineer` / `softcycle123` — Инженер по учету ПО (`IT_ASSET_MANAGER`)
- `finance_director` / `softcycle123` — Руководитель / Финансовый аналитик (`FINANCE_MANAGER`)
- `employee_cad` / `softcycle123` — Сотрудник (`EMPLOYEE`)

### Полезные команды
- Запуск регламентного контроля сроков лицензий:
  ~~~bash
  python manage.py check_license_expirations
  ~~~
- Запуск автотестов (локально на SQLite):
  ~~~bash
  USE_SQLITE=1 python manage.py test
  ~~~
- Имитация агента инвентаризации:
  ~~~bash
  python scripts/inventory_agent.py --simulate --url http://localhost:8000/api/v1/inventory/report/
  ~~~