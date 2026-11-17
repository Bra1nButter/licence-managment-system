# ✅ TASK 02: Реализация справочников, каталога ПО и рабочих станций (`apps.catalog`)

- **Статус:** ✅ **ВЫПОЛНЕНО**
- **Модуль:** `apps/catalog/`

## Цель задачи
Реализовать модели справочной информации (`Vendor`, `SoftwareCategory`, `LicenseType`), условно-постоянной информации (`SoftwareProduct` с признаком включения в Единый реестр российского ПО) и материальных активов (`Workstation`).

## Definition of Done (Критерии приемки)
- [x] Реализованы модели `Vendor`, `SoftwareCategory`, `LicenseType`, `SoftwareProduct`, `Workstation` в `apps/catalog/models.py`.
- [x] Добавлено ограничение уникальности `unique_product_version_vendor` на `(name, version, vendor)`.
- [x] Все 5 моделей зарегистрированы в `apps/catalog/admin.py` с фильтрами и поиском.
- [x] Написаны и успешно проходят unit-тесты в `apps/catalog/tests.py`.

<details>
<summary><b>📄 Отчет о выполнении (Implementation Log)</b></summary>

- Реализованы справочники и каталог ПО с поддержкой полей `is_domestic_registry` и `registry_number` (Минцифры РФ).
- Реализована модель `Workstation` с типами устройств (`PC`, `LAPTOP`, `SERVER`, `VM`) и статусами эксплуатации (`ACTIVE`, `REPAIR`, `DECOMMISSIONED`).
</details>