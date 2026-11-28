# ✅ TASK 01: Реализация модуля ядра, оргструктуры, RBAC и журнала аудита (`apps.core`)

- **Статус:** ✅ **ВЫПОЛНЕНО**
- **Модуль:** `apps/core/`

## Цель задачи
Реализовать фундаментальные модели организационной структуры предприятия (`Department`, `Employee`), подсистему аутентификации и разграничения прав доступа RBAC (4 роли по ТЗ п. 4.6, 4.9) и универсальный неизменяемый журнал аудита переходов жизненного цикла (`LifecycleLog`).

## Definition of Done (Критерии приемки)
- [x] Реализованы модели `Department`, `Employee`, `LifecycleLog` в `apps/core/models.py`.
- [x] Реализованы сервисы `log_lifecycle_event`, `get_user_employee`, `get_user_role` в `apps/core/services.py`.
- [x] Реализованы декоратор `role_required` (`apps/core/decorators.py`), контекстный процессор `rbac_context` (`apps/core/context_processors.py`), маршруты `/accounts/login/` и `/accounts/logout/`, шаблоны входа и `403.html`.
- [x] Настроена админ-панель в `apps/core/admin.py` с запретом модификации/удаления записей `LifecycleLog`.
- [x] Написаны и успешно проходят unit-тесты в `apps/core/tests.py`.