from django.contrib import admin
from apps.catalog.models import (
    LicenseType,
    SoftwareCategory,
    SoftwareProduct,
    Vendor,
    Workstation,
)


@admin.register(Vendor)
class VendorAdmin(admin.ModelAdmin):
    list_display = ("name", "country", "website", "support_email")
    list_filter = ("country",)
    search_fields = ("name", "country")


@admin.register(SoftwareCategory)
class SoftwareCategoryAdmin(admin.ModelAdmin):
    list_display = ("code", "name")
    search_fields = ("code", "name")


@admin.register(LicenseType)
class LicenseTypeAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "is_expirable")
    list_filter = ("is_expirable",)


@admin.register(SoftwareProduct)
class SoftwareProductAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "version",
        "vendor",
        "category",
        "is_domestic_registry",
        "registry_number",
        "criticality",
    )
    list_filter = ("is_domestic_registry", "criticality", "category", "vendor")
    search_fields = ("name", "version", "registry_number", "vendor__name")


@admin.register(Workstation)
class WorkstationAdmin(admin.ModelAdmin):
    list_display = (
        "hostname",
        "inventory_number",
        "device_type",
        "os_name",
        "department",
        "employee",
        "status",
        "last_seen_at",
    )
    list_filter = ("status", "device_type", "department")
    search_fields = ("hostname", "inventory_number", "ip_address", "employee__full_name")