# ✅ TASK 03: Реализация договоров, лицензий и конечного автомата ЖЦ (`apps.licenses` — часть 1)

- **Статус:** ✅ **ВЫПОЛНЕНО**
- **Модуль:** `apps/licenses/`

## Цель задачи
Реализовать модели договоров поставки (`Contract`) и лицензий (`License`), а также конечный автомат управления жизненным циклом ПО (`ALLOWED_STAGE_TRANSITIONS`, `transition_license_stage`, `refresh_expiring_licenses`).

## Definition of Done (Критерии приемки)
- [x] Реализованы модели `Contract` и `License` (7 этапов ЖЦ: `PLANNED`, `PURCHASED`, `RESERVE`, `ACTIVE`, `EXPIRING`, `EXPIRED`, `RETIRED`).
- [x] Реализована валидация графа переходов в `transition_license_stage` с автоматической записью в `LifecycleLog`.
- [x] Реализована процедура автоматического контроля сроков `refresh_expiring_licenses`.
- [x] Написаны unit-тесты в `apps/licenses/tests.py`.

<details>
<summary><b>📄 Отчет о выполнении (Implementation Log)</b></summary>

- В `apps/licenses/services.py` описан граф переходов `ALLOWED_STAGE_TRANSITIONS`.
- При попытке недопустимого перехода (например, из `RETIRED` в `ACTIVE`) выбрасывается `ValidationError`.
- Каждый успешный переход автоматически создает запись в `LifecycleLog`.
</details>