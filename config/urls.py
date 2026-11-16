from django.contrib import admin
from django.urls import path
from django.http import HttpResponse


def healthcheck_view(request):
    return HttpResponse("АИС SoftCycle: Система учета лицензий и ЖЦ ПО работает.", content_type="text/plain; charset=utf-8")


urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", healthcheck_view, name="healthcheck"),
]