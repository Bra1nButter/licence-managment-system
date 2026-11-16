# TASK 03: Реализация договоров, лицензий и конечного автомата ЖЦ (`apps.licenses` — часть 1)

## Цель задачи
Реализовать модели договоров поставки (`Contract`) и лицензий (`License`), а также сервисный механизм управления жизненным циклом ПО (Finite State Machine) с обязательным логированием переходов в `LifecycleLog`.

## Контекст
См. спецификацию в `docs/02_DATABASE_SCHEMA_AND_ENTITIES.md` (раздел 2.3) и граф переходов в `docs/01_SYSTEM_ARCHITECTURE.md`.

## Требования к реализации

### 1. Модели (`apps/licenses/models.py`)
1. `Contract` (Договор поставки):
   - поля: `contract_number` (`unique=True`), `signed_date`, `supplier_name`, `total_amount`, `valid_until`.
2. `License` (Лицензия ПО):
   - перечисление `LifecycleStage` (этапы ЖЦ):
     - `PLANNED` — «Планирование / Заявка»
     - `PURCHASED` — «Закуплено»
     - `RESERVE` — «В резерве (склад)»
     - `ACTIVE` — «В эксплуатации»
     - `EXPIRING` — «Требует продления (< 30 дн.)»
     - `EXPIRED` — «Истек срок действия»
     - `RETIRED` — «Выведено из эксплуатации (списано)»
   - поля: `software_product` (`FK`), `license_type` (`FK`), `contract` (`FK`, `null=True`), `license_key`, `total_seats`, `unit_cost`, `annual_renewal_cost`, `start_date`, `expiration_date`, `lifecycle_stage`, `responsible` (`FK` к `core.Employee`, `null=True`), `notes`.
   - расчетные свойства (`@property`):
     - `days_until_expiration`: количество дней до `expiration_date` (или `None`, если бессрочная).

### 2. Конечный автомат ЖЦ (`apps/licenses/services.py`)
1. Определить карту допустимых переходов `ALLOWED_STAGE_TRANSITIONS`:
   - `PLANNED` -> `PURCHASED`, `RETIRED`
   - `PURCHASED` -> `RESERVE`, `ACTIVE`
   - `RESERVE` -> `ACTIVE`, `EXPIRING`, `EXPIRED`, `RETIRED`
   - `ACTIVE` -> `RESERVE`, `EXPIRING`, `EXPIRED`, `RETIRED`
   - `EXPIRING` -> `ACTIVE` (при продлении), `EXPIRED`, `RETIRED`
   - `EXPIRED` -> `ACTIVE` (при продлении), `RETIRED`
   - `RETIRED` -> `[]` (терминальный этап)
2. Реализовать функцию `transition_license_stage(license_obj, new_stage, actor=None, comment="")`:
   - проверяет допустимость перехода (иначе выбрасывает `ValidationError`);
   - обновляет `license_obj.lifecycle_stage`;
   - вызывает `log_lifecycle_event(...)` из `apps.core.services`.
3. Реализовать сервис `refresh_expiring_licenses(reference_date=None)`:
   - находит лицензии в статусах `ACTIVE` / `RESERVE`, у которых `expiration_date < reference_date`, и переводит их в `EXPIRED`;
   - находит лицензии в статусе `ACTIVE`, у которых `0 <= (expiration_date - reference_date).days <= 30`, и переводит их в `EXPIRING`.

### 3. Тесты (`apps/licenses/tests.py`)
- Тест успешного перехода по цепочке `PLANNED -> PURCHASED -> RESERVE -> ACTIVE -> RETIRED` с проверкой создания записей в `LifecycleLog`.
- Тест блокировки недопустимого перехода (например, `RETIRED -> ACTIVE`).
- Тест автоматического перевода истекающих и просроченных лицензий через `refresh_expiring_licenses`.

## Definition of Done (Критерии приемки)
- [ ] Модели `Contract` и `License` созданы, миграции применены, модели зарегистрированы в админке.
- [ ] Все unit-тесты переходов ЖЦ проходят.