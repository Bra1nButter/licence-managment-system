from django.contrib import admin
from apps.licenses.models import Contract, Installation, License, SoftwareRequest


@admin.register(Contract)
class ContractAdmin(admin.ModelAdmin):
    list_display = ("contract_number", "signed_date", "supplier_name", "total_amount", "valid_until")
    search_fields = ("contract_number", "supplier_name")


@admin.register(License)
class LicenseAdmin(admin.ModelAdmin):
    list_display = (
        "software_product",
        "license_key",
        "license_type",
        "lifecycle_stage",
        "total_seats",
        "used_seats",
        "available_seats",
        "expiration_date",
        "unit_cost",
    )
    list_filter = ("lifecycle_stage", "license_type", "software_product__is_domestic_registry")
    search_fields = ("license_key", "software_product__name", "contract__contract_number")


@admin.register(Installation)
class InstallationAdmin(admin.ModelAdmin):
    list_display = (
        "workstation",
        "software_product",
        "license",
        "installed_at",
        "is_active",
        "is_compliant",
        "discovered_by_agent",
    )
    list_filter = ("is_active", "discovered_by_agent", "software_product")
    search_fields = ("workstation__hostname", "software_product__name", "license__license_key")


@admin.register(SoftwareRequest)
class SoftwareRequestAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "requester",
        "workstation",
        "software_product",
        "request_type",
        "status",
        "allocated_license",
        "created_at",
    )
    list_filter = ("status", "request_type")
    search_fields = ("requester__full_name", "software_product__name", "justification")