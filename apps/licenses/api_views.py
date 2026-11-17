import json
from datetime import date
from django.conf import settings
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from apps.catalog.models import SoftwareCategory, SoftwareProduct, Vendor, Workstation
from apps.core.models import Department
from apps.core.services import log_lifecycle_event
from apps.licenses.models import Installation, License
from apps.licenses.services import allocate_license_to_workstation


@csrf_exempt
@require_POST
def inventory_report_api(request):
    """REST API приема данных инвентаризации от Python-агента рабочих станций."""
    token = request.headers.get("X-API-Token", "")
    if token != settings.INVENTORY_API_TOKEN:
        return JsonResponse(
            {"status": "error", "detail": "Invalid or missing X-API-Token"},
            status=401,
        )

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return JsonResponse({"status": "error", "detail": "Invalid JSON payload"}, status=400)

    hostname = (payload.get("hostname") or "").strip()
    inventory_number = (payload.get("inventory_number") or hostname).strip()
    if not hostname:
        return JsonResponse({"status": "error", "detail": "Field 'hostname' is required"}, status=400)

    default_dept, _ = Department.objects.get_or_create(
        code="IT-01",
        defaults={"name": "Департамент информационных технологий"},
    )

    workstation, _ = Workstation.objects.update_or_create(
        hostname=hostname,
        defaults={
            "inventory_number": inventory_number,
            "ip_address": payload.get("ip_address") or "127.0.0.1",
            "os_name": payload.get("os_name") or "Unknown OS",
            "department": default_dept,
            "last_seen_at": timezone.now(),
        },
    )

    installed_list = payload.get("installed_software", [])
    confirmed = 0
    newly_allocated = 0
    unlicensed_detected = 0

    default_vendor, _ = Vendor.objects.get_or_create(
        name="Неизвестный вендор (Автообнаружение)",
        defaults={"country": "Не указана"},
    )
    default_category, _ = SoftwareCategory.objects.get_or_create(
        code="MISC",
        defaults={"name": "Прикладное ПО"},
    )

    for item in installed_list:
        sw_name = (item.get("name") or "").strip()
        sw_version = (item.get("version") or "1.0").strip()
        if not sw_name:
            continue

        product = SoftwareProduct.objects.filter(name=sw_name, version=sw_version).first()
        if not product:
            product = SoftwareProduct.objects.create(
                name=sw_name,
                version=sw_version,
                vendor=default_vendor,
                category=default_category,
            )

        existing = Installation.objects.filter(
            workstation=workstation,
            software_product=product,
            is_active=True,
        ).first()

        if existing:
            confirmed += 1
            continue

        candidate_licenses = License.objects.filter(
            software_product=product,
            lifecycle_stage__in=[
                License.LifecycleStage.ACTIVE,
                License.LifecycleStage.RESERVE,
                License.LifecycleStage.EXPIRING,
            ],
        )
        free_license = next((lic for lic in candidate_licenses if lic.available_seats > 0), None)

        if free_license:
            inst = allocate_license_to_workstation(license_obj=free_license, workstation=workstation)
            inst.discovered_by_agent = True
            inst.save(update_fields=["discovered_by_agent"])
            newly_allocated += 1
        else:
            inst = Installation.objects.create(
                workstation=workstation,
                software_product=product,
                license=None,
                installed_at=date.today(),
                is_active=True,
                discovered_by_agent=True,
            )
            log_lifecycle_event(
                entity_type="Installation",
                entity_id=inst.pk,
                entity_repr=str(inst),
                previous_state="NONE",
                new_state="UNLICENSED_DETECTED",
                comment=f"Агент инвентаризации обнаружил установку без свободной лицензии на {workstation.hostname}",
            )
            unlicensed_detected += 1

    return JsonResponse(
        {
            "status": "ok",
            "workstation": workstation.hostname,
            "confirmed_installations": confirmed,
            "newly_allocated_licenses": newly_allocated,
            "unlicensed_detected": unlicensed_detected,
        }
    )