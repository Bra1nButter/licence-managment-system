# TASK 06: REST API приема телеметрии и Python-агент автоматической инвентаризации (`scripts/inventory_agent.py`)

## Цель задачи
Реализовать автоматический сбор данных об установленном ПО с рабочих станций предприятия и передачу их в АИС «SoftCycle» по защищенному HTTP API.

## Требования к реализации

### 1. Серверный эндпоинт (`apps/licenses/api_views.py`)
- Маршрут: `POST /api/v1/inventory/report/`
- Авторизация: проверка заголовка `X-API-Token` со значением `settings.INVENTORY_API_TOKEN` (при несовпадении возвращать `401 Unauthorized`).
- Входной JSON-пакет:
  ~~~json
  {
    "inventory_number": "INV-PC-001",
    "hostname": "WS-BUH-01",
    "ip_address": "192.168.10.25",
    "os_name": "Astra Linux SE 1.7",
    "installed_software": [
      {"name": "МойОфис Стандартный", "version": "2.6"},
      {"name": "Kaspersky Endpoint Security", "version": "12.1"}
    ]
  }
  ~~~
- Логика обработки:
  1. Находит или обновляет `Workstation` по `hostname` / `inventory_number`, обновляет `last_seen_at = timezone.now()`.
  2. Для каждого элемента в `installed_software` ищет `SoftwareProduct` по `(name, version)`.
  3. Если на данной рабочей станции еще нет активной записи `Installation` для этого ПО:
     - ищет свободную активную лицензию (`available_seats > 0`);
     - если свободная лицензия найдена — привязывает ее; если нет — создает `Installation` с `license=None` и `discovered_by_agent=True` (фиксируя нелицензионную установку для SAM-инженера!).
  4. Возвращает JSON-отчет: сколько установок подтверждено, сколько новых обнаружено, сколько нелицензионных.

### 2. Клиентский скрипт агента (`scripts/inventory_agent.py`)
- Автономный консольный скрипт на стандартной библиотеке Python + `requests`.
- Собирает реальные сведения об ОС (`platform`, `socket`) или запускается в режиме `--simulate` для отправки тестового пакета телеметрии на `http://localhost:8000/api/v1/inventory/report/`.

### 3. Тесты (`apps/licenses/tests.py`)
- Тест отказа при неверном `X-API-Token` (`401`).
- Тест успешной обработки пакета телеметрии: создание новой записи `Installation` с `discovered_by_agent=True`.

## Definition of Done (Критерии приемки)
- [ ] Эндпоинт `/api/v1/inventory/report/` работает и покрыт тестами.
- [ ] Скрипт `python scripts/inventory_agent.py --simulate` успешно отправляет данные в работающий сервер.