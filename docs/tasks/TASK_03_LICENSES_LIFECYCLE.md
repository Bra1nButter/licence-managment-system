# ✅ TASK 03: Реализация договоров, лицензий и конечного автомата ЖЦ (`apps.licenses` — часть 1)

- **Статус:** ✅ **ВЫПОЛНЕНО**
- **Модуль:** `apps/licenses/`

## Цель задачи
Реализовать модели договоров поставки (`Contract`) и лицензий (`License`), а также конечный автомат управления жизненным циклом ПО (`ALLOWED_STAGE_TRANSITIONS`, `transition_license_stage`, `refresh_expiring_licenses`, management-команда `check_license_expirations`).

## Definition of Done (Критерии приемки)
- [x] Реализованы модели `Contract` и `License` (7 этапов ЖЦ: `PLANNED`, `PURCHASED`, `RESERVE`, `ACTIVE`, `EXPIRING`, `EXPIRED`, `RETIRED`).
- [x] Реализована валидация графа переходов и блокировка перевода активных лицензий в `RESERVE`/`PLANNED`/`RETIRED` при наличии инсталляций с автоматической записью в `LifecycleLog`.
- [x] Реализована процедура автоматического контроля сроков `refresh_expiring_licenses` (включая `RESERVE -> EXPIRING` и `-> EXPIRED`) и команда `python manage.py check_license_expirations`.
- [x] Написаны unit-тесты в `apps/licenses/tests.py`.