from apps.core.models import Employee
from apps.core.services import get_user_employee, get_user_role


def rbac_context(request):
    """Передает профиль сотрудника и права RBAC во все HTML-шаблоны."""
    user = getattr(request, "user", None)
    emp = get_user_employee(user)
    role = get_user_role(user)
    role_display = Employee.Role(role).label if role else ""

    return {
        "current_employee": emp,
        "current_role": role,
        "current_role_display": role_display,
        "is_admin": role == Employee.Role.ADMIN,
        "is_sam_manager": role in (Employee.Role.ADMIN, Employee.Role.IT_ASSET_MANAGER),
        "is_finance_manager": role == Employee.Role.FINANCE_MANAGER,
        "is_request_reviewer": role in (
            Employee.Role.ADMIN,
            Employee.Role.IT_ASSET_MANAGER,
            Employee.Role.FINANCE_MANAGER,
        ),
        "is_analytics_viewer": role in (
            Employee.Role.ADMIN,
            Employee.Role.IT_ASSET_MANAGER,
            Employee.Role.FINANCE_MANAGER,
        ),
    }