from django.contrib import admin
from apps.core.models import Department, Employee, LifecycleLog


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "manager_name")
    search_fields = ("code", "name", "manager_name")


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ("personnel_number", "full_name", "department", "position", "role", "status")
    list_filter = ("status", "role", "department")
    search_fields = ("personnel_number", "full_name", "email", "position")


@admin.register(LifecycleLog)
class LifecycleLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "entity_type", "entity_repr", "previous_state", "new_state", "actor")
    list_filter = ("entity_type", "new_state")
    search_fields = ("entity_repr", "comment")
    readonly_fields = (
        "entity_type",
        "entity_id",
        "entity_repr",
        "previous_state",
        "new_state",
        "actor",
        "comment",
        "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False