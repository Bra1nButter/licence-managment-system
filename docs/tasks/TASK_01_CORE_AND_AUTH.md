# TASK 01: Реализация модуля ядра, оргструктуры, RBAC и журнала аудита (`apps.core`)

## Цель задачи
Реализовать фундаментальные модели организационной структуры предприятия (`Department`, `Employee`), ролевую модель пользователей и универсальный журнал аудита переходов жизненного цикла (`LifecycleLog`).

## Контекст
См. спецификацию полей в `docs/02_DATABASE_SCHEMA_AND_ENTITIES.md` (раздел 2.1).

## Требования к реализации

### 1. Модели (`apps/core/models.py`)
1. `Department` (Подразделение):
   - поля: `code` (уникальный), `name`, `manager_name`.
   - метод `__str__`: возвращает `"{code} — {name}"`.
2. `Employee` (Сотрудник — материальная сущность):
   - перечисления (`TextChoices`):
     - `Role`: `ADMIN` («Администратор ИС»), `IT_ASSET_MANAGER` («Инженер по учету ПО»), `FINANCE_MANAGER` («Руководитель / Финансовый аналитик»), `EMPLOYEE` («Сотрудник»).
     - `Status`: `ACTIVE` («Работает»), `DISMISSED` («Уволен»).
   - поля: `user` (`OneToOneField` к `settings.AUTH_USER_MODEL`, `null=True, blank=True`), `personnel_number` (`unique=True`), `full_name`, `email`, `position`, `department` (`ForeignKey`), `role`, `status`, `hired_at`, `dismissed_at`.
3. `LifecycleLog` (Журнал событий ЖЦ — оперативная информация):
   - поля: `entity_type`, `entity_id`, `entity_repr`, `previous_state`, `new_state`, `actor` (`ForeignKey` на `Employee`, `null=True`), `comment`, `created_at` (`auto_now_add=True`).
   - сортировка по умолчанию: `ordering = ["-created_at"]`.

### 2. Сервисный слой (`apps/core/services.py`)
Создать функцию/сервис `log_lifecycle_event(entity_type, entity_id, entity_repr, previous_state, new_state, actor=None, comment="")`, которая записывает событие в `LifecycleLog`.

### 3. Админ-панель (`apps/core/admin.py`)
- Зарегистрировать `Department`, `Employee`, `LifecycleLog`.
- Для `LifecycleLog` запретить редактирование и удаление записей через админку (`has_change_permission = False`, `has_delete_permission = False`), чтобы гарантировать неизменяемость аудита.

### 4. Тесты (`apps/core/tests.py`)
- Написать тесты создания подразделения, сотрудника и записи в `LifecycleLog`.

## Definition of Done (Критерии приемки)
- [ ] Выполнены `python manage.py makemigrations core` и `python manage.py migrate`.
- [ ] Все тесты `pytest` или `python manage.py test apps.core` проходят успешно.