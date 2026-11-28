from typing import Optional
from apps.core.models import Employee, LifecycleLog


def get_user_employee(user) -> Optional[Employee]:
    """Возвращает профиль сотрудника, привязанный к учетной записи пользователя."""
    if not user or not getattr(user, "is_authenticated", False):
        return None
    try:
        return user.employee_profile
    except Employee.DoesNotExist:
        return None


def get_user_role(user) -> Optional[str]:
    """Определяет действующую RBAC-роль пользователя."""
    if not user or not getattr(user, "is_authenticated", False):
        return None
    emp = get_user_employee(user)
    if user.is_superuser:
        if emp and emp.status != Employee.Status.ACTIVE:
            return None
        return emp.role if emp else Employee.Role.ADMIN
    if emp is None or emp.status != Employee.Status.ACTIVE:
        return None
    return emp.role


def log_lifecycle_event(
    *,
    entity_type: str,
    entity_id: int,
    entity_repr: str,
    previous_state: str,
    new_state: str,
    actor: Optional[Employee] = None,
    comment: str = "",
) -> LifecycleLog:
    """Создает неизменяемую запись в журнале аудита жизненного цикла."""
    return LifecycleLog.objects.create(
        entity_type=entity_type,
        entity_id=entity_id,
        entity_repr=str(entity_repr)[:255],
        previous_state=str(previous_state or ""),
        new_state=str(new_state),
        actor=actor,
        comment=comment,
    )