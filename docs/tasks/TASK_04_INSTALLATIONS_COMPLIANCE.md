# ✅ TASK 04: Инсталляции ПО, контроль квот (Compliance), рехарвестинг и заявки (`apps.licenses` — часть 2)

- **Статус:** ✅ **ВЫПОЛНЕНО**
- **Модуль:** `apps/licenses/`

## Цель задачи
Реализовать учет фактических установок ПО (`Installation`), полный цикл обработки заявок сотрудников (`SoftwareRequest`), транзакционную проверку лицензионных квот (`allocate_license_to_workstation`) и автоматический возврат неиспользуемых лицензий (`execute_reharvesting`).

## Definition of Done (Критерии приемки)
- [x] Реализованы модели `Installation` (со свойством `is_compliant`, проверяющим статус, срок действия и перерасход квоты) и `SoftwareRequest`.
- [x] Реализованы сервисы `allocate_license_to_workstation` (с `select_for_update`), `deactivate_installation`, `find_reharvesting_candidates`, `execute_reharvesting`, `approve_software_request`, `reject_software_request`, `fulfill_software_request`.
- [x] В веб-интерфейсе реализованы выдача лицензий, деактивация/привязка установок и обработка заявок.
- [x] Написаны unit-тесты контроля квот, рехарвестинга и workflow заявок в `apps/licenses/tests.py`.