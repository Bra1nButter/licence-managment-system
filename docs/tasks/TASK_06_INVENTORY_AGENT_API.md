# ✅ TASK 06: REST API приема телеметрии и Python-агент автоматической инвентаризации (`scripts/inventory_agent.py`)

- **Статус:** ✅ **ВЫПОЛНЕНО**
- **Модуль:** `apps/licenses/api_views.py`, `scripts/inventory_agent.py`

## Цель задачи
Реализовать автоматический сбор данных об установленном ПО с рабочих станций предприятия и передачу их в АИС «SoftCycle» по защищенному HTTP API.

## Definition of Done (Критерии приемки)
- [x] Реализован эндпоинт `POST /api/v1/inventory/report/` с проверкой заголовка `X-API-Token`.
- [x] Автоматическое сопоставление обнаруженного ПО со свободными лицензиями или регистрация нелицензионной установки (`discovered_by_agent=True`, `license=None`).
- [x] Создан консольный агент `scripts/inventory_agent.py` с поддержкой флага `--simulate`.
- [x] Эндпоинт покрыт тестами в `apps/licenses/tests.py`.

<details>
<summary><b>📄 Отчет о выполнении (Implementation Log)</b></summary>

- Реализован обработчик `inventory_report_api` в `apps/licenses/api_views.py`.
- Клиентский скрипт `scripts/inventory_agent.py` не требует сторонних зависимостей (использует стандартный `urllib.request`) и может запускаться на любом ПК с Python 3.
</details>