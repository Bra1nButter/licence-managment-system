from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.http import HttpResponse
from django.urls import path
from apps.licenses.api_views import inventory_report_api
from apps.reports import views as report_views


def healthcheck_view(request):
    return HttpResponse(
        "АИС SoftCycle: Система учета лицензий и ЖЦ ПО работает.",
        content_type="text/plain; charset=utf-8",
    )


urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", healthcheck_view, name="healthcheck"),
    # Аутентификация
    path(
        "accounts/login/",
        auth_views.LoginView.as_view(
            template_name="registration/login.html",
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    # Веб-интерфейс АИС SoftCycle
    path("", report_views.dashboard_view, name="dashboard"),
    path("licenses/", report_views.license_list_view, name="license_list"),
    path("licenses/allocate/", report_views.license_allocate_view, name="license_allocate"),
    path("licenses/refresh-expirations/", report_views.refresh_expirations_view, name="refresh_expirations"),
    path("licenses/<int:pk>/transition/", report_views.license_transition_view, name="license_transition"),
    path("installations/", report_views.installation_list_view, name="installation_list"),
    path("installations/reharvest/", report_views.trigger_reharvest_view, name="trigger_reharvest"),
    path("installations/<int:pk>/deactivate/", report_views.installation_deactivate_view, name="installation_deactivate"),
    path("installations/<int:pk>/assign/", report_views.installation_assign_license_view, name="installation_assign_license"),
    path("requests/", report_views.request_list_view, name="request_list"),
    path("requests/<int:pk>/action/", report_views.request_action_view, name="request_action"),
    path("reports/economics/", report_views.economics_view, name="economics"),
    path("reports/audit/", report_views.audit_log_view, name="audit_log"),
    # Экспорт отчетов
    path("reports/export/compliance.xlsx", report_views.export_compliance_xlsx_view, name="export_xlsx"),
    path("reports/export/commissioning-act.pdf", report_views.export_commissioning_pdf_view, name="export_pdf"),
    # REST API агента инвентаризации
    path("api/v1/inventory/report/", inventory_report_api, name="inventory_report_api"),
]