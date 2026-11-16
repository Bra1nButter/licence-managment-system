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
│   ├── core/               # Подразделения, сотрудники, RBAC-роли, журнал аудита ЖЦ
│   ├── catalog/            # Справочники вендоров, категорий, реестр ПО и рабочие станции
│   ├── licenses/           # Договоры, лицензии, конечный автомат ЖЦ (FSM), инсталляции, заявки
│   └── reports/            # Дашборд, генерация Excel/PDF, расчет экономического эффекта
├── docs/                   # Полная документация проекта и ТЗ для курсовой и ИИ-агентов
│   ├── 00_INDEX_AND_AGENT_GUIDE.md
│   ├── 01_SYSTEM_ARCHITECTURE.md
│   ├── 02_DATABASE_SCHEMA_AND_ENTITIES.md
│   ├── 03_TECHNICAL_SPECIFICATION_GOST.md
│   ├── 04_COURSEWORK_MAPPING.md
│   └── tasks/              # Пошаговые задачи для ИИ-агентов разработчиков (TASK_01 .. TASK_06)
├── templates/              # Базовые HTML-шаблоны
├── Dockerfile
├── docker-compose.yml
├── entrypoint.sh
├── manage.py
└── requirements.txt
~~~

---

## Быстрый старт (Docker)

1. Соберите и запустите контейнеры PostgreSQL и Django:
   ~~~bash
   docker compose up --build -d
   ~~~
2. Проверьте работоспособность сервиса:
   - Веб-приложение: `http://localhost:8000/health/`
   - Панель администратора: `http://localhost:8000/admin/`

3. После выполнения задач ИИ-агентами (`TASK_01`–`TASK_06`) наполните БД демонстрационными данными:
   ~~~bash
   docker compose exec web python manage.py seed_demo_data
   ~~~

---

## Работа с ИИ-агентами разработчиками

Вся проектная документация и декомпозированные задачи находятся в директории `docs/`.
Для пошаговой разработки направьте вашего ИИ-агента (Cursor / Claude Code / Windsurf / Copilot) в файл:
- **`docs/00_INDEX_AND_AGENT_GUIDE.md`** — точка входа и правила разработки.
- **`docs/tasks/TASK_01_CORE_AND_AUTH.md` ... `TASK_06_INVENTORY_AGENT_API.md`** — атомарные ТЗ с критериями приемки (DoD).