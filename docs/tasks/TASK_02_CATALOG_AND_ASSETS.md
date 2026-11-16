# TASK 02: Реализация справочников, каталога ПО и рабочих станций (`apps.catalog`)

## Цель задачи
Реализовать модели справочной информации (`Vendor`, `SoftwareCategory`, `LicenseType`), условно-постоянной информации (`SoftwareProduct`) и материальных активов ИТ-инфраструктуры (`Workstation`).

## Контекст
См. спецификацию полей в `docs/02_DATABASE_SCHEMA_AND_ENTITIES.md` (раздел 2.2).

## Требования к реализации

### 1. Модели (`apps/catalog/models.py`)
1. `Vendor` (Вендор / Правообладатель):
   - поля: `name` (`unique=True`), `country`, `website`, `support_email`.
2. `SoftwareCategory` (Категория ПО):
   - поля: `code` (`unique=True`), `name`.
3. `LicenseType` (Тип лицензирования):
   - поля: `code` (`unique=True`), `name`, `is_expirable` (`BooleanField`, по умолчанию `True`).
4. `SoftwareProduct` (Программный продукт):
   - перечисление `Criticality`: `LOW` («Низкая»), `MEDIUM` («Средняя»), `HIGH` («Высокая»), `CRITICAL` («Критическая»).
   - поля: `name`, `version`, `vendor` (`FK`), `category` (`FK`), `is_domestic_registry` (`BooleanField`), `registry_number`, `criticality`.
   - ограничение уникальности `UniqueConstraint` на пару `(name, version, vendor)`.
5. `Workstation` (Рабочая станция / Сервер):
   - перечисление `DeviceType`: `PC` («ПК»), `LAPTOP` («Ноутбук»), `SERVER` («Сервер»), `VM` («Виртуальная машина»).
   - перечисление `Status`: `ACTIVE` («В эксплуатации»), `REPAIR` («В ремонте»), `DECOMMISSIONED` («Списан»).
   - поля: `inventory_number` (`unique=True`), `hostname` (`unique=True`), `ip_address`, `device_type`, `os_name`, `department` (`FK` к `core.Department`), `employee` (`FK` к `core.Employee`, `null=True, blank=True`), `status`, `last_seen_at`.

### 2. Админ-панель (`apps/catalog/admin.py`)
- Зарегистрировать все 5 моделей с поиском (`search_fields`), фильтрами (`list_filter` по `is_domestic_registry`, `criticality`, `device_type`, `status`) и отображением ключевых колонок (`list_display`).

### 3. Тесты (`apps/catalog/tests.py`)
- Проверить создание всех справочников, уникальность `(name, version, vendor)` у `SoftwareProduct` и привязку `Workstation` к сотруднику и подразделению.

## Definition of Done (Критерии приемки)
- [ ] Выполнены миграции `makemigrations catalog` и `migrate`.
- [ ] Тесты `python manage.py test apps.catalog` проходят без ошибок.