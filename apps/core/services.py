from typing import Optional
from apps.core.models import Employee, LifecycleLog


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