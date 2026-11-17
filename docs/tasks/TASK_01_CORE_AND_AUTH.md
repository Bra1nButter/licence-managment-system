# ✅ TASK 01: Реализация модуля ядра, оргструктуры, RBAC и журнала аудита (`apps.core`)

- **Статус:** ✅ **ВЫПОЛНЕНО**
- **Модуль:** `apps/core/`

## Цель задачи
Реализовать фундаментальные модели организационной структуры предприятия (`Department`, `Employee`), ролевую модель пользователей (4 роли RBAC) и универсальный неизменяемый журнал аудита переходов жизненного цикла (`LifecycleLog`).

## Definition of Done (Критерии приемки)
- [x] Реализованы модели `Department`, `Employee`, `LifecycleLog` в `apps/core/models.py`.
- [x] Реализован сервис `log_lifecycle_event` в `apps/core/services.py`.
- [x] Настроена админ-панель в `apps/core/admin.py` с запретом модификации/удаления записей `LifecycleLog`.
- [x] Написаны и успешно проходят unit-тесты в `apps/core/tests.py`.

<details>
<summary><b>📄 Отчет о выполнении (Implementation Log)</b></summary>

- Созданы модели `Department`, `Employee` (роли `ADMIN`, `IT_ASSET_MANAGER`, `FINANCE_MANAGER`, `EMPLOYEE`; статусы `ACTIVE`, `DISMISSED`) и `LifecycleLog`.
- Добавлена функция `log_lifecycle_event(...)`, фиксирующая время, субъект, старое и новое состояние объекта.
- В `LifecycleLogAdmin` переопределены `has_add_permission`, `has_change_permission`, `has_delete_permission` (`return False`).
</details>