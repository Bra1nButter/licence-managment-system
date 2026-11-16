# TASK 04: Инсталляции ПО, контроль квот (Compliance), рехарвестинг и заявки (`apps.licenses` — часть 2)

## Цель задачи
Завершить модуль `apps.licenses`: реализовать учет фактических установок ПО (`Installation`), заявки сотрудников (`SoftwareRequest`), проверку лицензионных квот (Compliance) и функцию возврата неиспользуемых лицензий (рехарвестинг).

## Контекст
См. спецификацию в `docs/02_DATABASE_SCHEMA_AND_ENTITIES.md` (раздел 2.3) и требования к функциям обработки данных в `docs/03_TECHNICAL_SPECIFICATION_GOST.md` (п. 4.1).

## Требования к реализации

### 1. Модели (`apps/licenses/models.py`)
1. `Installation` (Установка ПО на ПК):
   - поля: `workstation` (`FK`), `software_product` (`FK`), `license` (`FK`, `null=True, blank=True`), `installed_at`, `uninstalled_at`, `is_active` (`default=True`), `discovered_by_agent` (`default=False`).
   - свойство `is_compliant`: возвращает `True`, если `license` не `None` и `license.lifecycle_stage in [ACTIVE, EXPIRING]`, иначе `False` (нелицензионная или просроченная установка).
2. `SoftwareRequest` (Заявка на ПО):
   - перечисления: `RequestType` (`NEW_INSTALL`, `RENEWAL`), `Status` (`NEW`, `APPROVED`, `FULFILLED`, `REJECTED`).
   - поля: `requester` (`FK`), `workstation` (`FK`, `null=True`), `software_product` (`FK`), `request_type`, `justification`, `status`, `allocated_license` (`FK`, `null=True`), `reviewed_by` (`FK`, `null=True`), `created_at`.
3. Дополнить модель `License` расчетными свойствами/методами:
   - `used_seats`: количество активных установок (`installations.filter(is_active=True).count()`).
   - `available_seats`: `max(0, total_seats - used_seats)`.
   - `is_overallocated`: `used_seats > total_seats`.

### 2. Сервисы (`apps/licenses/services.py`)
1. `allocate_license_to_workstation(license_obj, workstation, actor=None)`:
   - проверяет, что `license_obj.available_seats > 0` и лицензия не в статусах `EXPIRED`/`RETIRED` (иначе `ValidationError`);
   - если лицензия была в `RESERVE`, автоматически переводит ее в `ACTIVE`;
   - создает активную запись `Installation` и пишет событие в `LifecycleLog`.
2. `find_reharvesting_candidates()` (Рехарвестинг):
   - возвращает выборку активных `Installation` (`is_active=True`, `license__isnull=False`), у которых:
     - либо `workstation.status == DECOMMISSIONED`,
     - либо `workstation.employee.status == DISMISSED`.
3. `execute_reharvesting(actor=None)`:
   - деактивирует найденные установки (`is_active=False`, проставляет `uninstalled_at`), освобождает места в лицензии, а если у лицензии `used_seats == 0`, возвращает ее в этап `RESERVE`, логируя каждое действие в `LifecycleLog`.
4. `fulfill_software_request(request_obj, license_obj, reviewer)`:
   - выдает лицензию по заявке, создавая `Installation` через `allocate_license_to_workstation`, и переводит заявку в `FULFILLED`.

### 3. Тесты (`apps/licenses/tests.py`)
- Тест контроля квоты: попытка активировать 3-ю установку на лицензию с `total_seats=2` должна вызывать `ValidationError`.
- Тест обнаружения нелицензионной установки (`license=None` -> `is_compliant == False`).
- Тест рехарвестинга: при увольнении сотрудника (`DISMISSED`) `execute_reharvesting()` освобождает лицензию и переводит ее в `RESERVE`.

## Definition of Done (Критерии приемки)
- [ ] Миграции созданы и применены.
- [ ] Модели `Installation` и `SoftwareRequest` добавлены в админку.
- [ ] Все unit-тесты проходят успешно.