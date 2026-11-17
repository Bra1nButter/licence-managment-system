# ✅ TASK 04: Инсталляции ПО, контроль квот (Compliance), рехарвестинг и заявки (`apps.licenses` — часть 2)

- **Статус:** ✅ **ВЫПОЛНЕНО**
- **Модуль:** `apps/licenses/`

## Цель задачи
Реализовать учет фактических установок ПО (`Installation`), заявки сотрудников (`SoftwareRequest`), проверку лицензионных квот (`allocate_license_to_workstation`) и автоматический возврат неиспользуемых лицензий (`execute_reharvesting`).

## Definition of Done (Критерии приемки)
- [x] Реализованы модели `Installation` (со свойством `is_compliant`) и `SoftwareRequest`.
- [x] В модель `License` добавлены расчетные свойства `used_seats`, `available_seats`, `is_overallocated`, `utilization_percent`.
- [x] Реализованы сервисы `allocate_license_to_workstation`, `find_reharvesting_candidates`, `execute_reharvesting`, `fulfill_software_request`.
- [x] Написаны unit-тесты контроля квот и рехарвестинга в `apps/licenses/tests.py`.

<details>
<summary><b>📄 Отчет о выполнении (Implementation Log)</b></summary>

- Реализована строгая проверка квот: при `available_seats <= 0` выдача лицензии блокируется.
- Сервис `execute_reharvesting` находит активные установки на списанных ПК (`DECOMMISSIONED`) и у уволенных сотрудников (`DISMISSED`), деактивирует их и возвращает освободившиеся лицензии в этап `RESERVE`.
</details>