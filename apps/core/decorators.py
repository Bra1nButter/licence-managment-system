from functools import wraps
from django.conf import settings
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import render
from apps.core.models import Employee
from apps.core.services import get_user_employee, get_user_role


def role_required(*allowed_roles: str):
    """Ограничивает доступ к представлению указанными RBAC-ролями."""
    valid_roles = allowed_roles or (
        Employee.Role.ADMIN,
        Employee.Role.IT_ASSET_MANAGER,
        Employee.Role.FINANCE_MANAGER,
        Employee.Role.EMPLOYEE,
    )

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path(), settings.LOGIN_URL)

            role = get_user_role(request.user)
            if role not in valid_roles:
                return render(
                    request,
                    "403.html",
                    {
                        "required_roles": [Employee.Role(r).label for r in valid_roles],
                        "current_role_label": Employee.Role(role).label if role else "Не назначена / Уволен",
                    },
                    status=403,
                )

            request.current_employee = get_user_employee(request.user)
            request.current_role = role
            return view_func(request, *args, **kwargs)

        return _wrapped_view

    return decorator