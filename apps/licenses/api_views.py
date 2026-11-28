import hmac
import ipaddress
import json
from datetime import date
from django.conf import settings
from django.db import transaction
from django.db.models import Case, IntegerField, Q, Value, When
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
    expected_token = getattr(settings, "INVENTORY_API_TOKEN", "")
    token = request.headers.get("X-API-Token", "")
    if not expected_token or not token or not hmac.compare_digest(token, expected_token):
        return JsonResponse(
            {"status": "error", "detail": "Invalid or missing X-API-Token"},
            status=401,
        )

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({"status": "error", "detail": "Invalid JSON payload"}, status=400)

    if not isinstance(payload, dict):
        return JsonResponse({"status": "error", "detail": "JSON payload must be an object"}, status=400)

    hostname = str(payload.get("hostname") or "").strip()
    if not hostname or len(hostname) > 100:
        return JsonResponse(
            {"status": "error", "detail": "Field 'hostname' is required and must be <= 100 chars"},
            status=400,
        )

    raw_ip = payload.get("ip_address")
    valid_ip = None
    if raw_ip not in (None, ""):
        try:
            valid_ip = str(ipaddress.ip_address(str(raw_ip).strip()))
        except ValueError:
            return JsonResponse({"status": "error", "detail": "Invalid 'ip_address'"}, status=400)

    installed_list = payload.get("installed_software", [])
    if not isinstance(installed_list, list):
        return JsonResponse(
            {"status": "error", "detail": "Field 'installed_software' must be a list"},
            status=400,
        )

    default_dept, _ = Department.objects.get_or_create(
        code="IT-01",
        defaults={"name": "Департамент информационных технологий"},
    )

    workstation = Workstation.objects.filter(hostname=hostname).first()
    if workstation is None:
        raw_inv = payload.get("inventory_number")
        inventory_number = str(raw_inv).strip()[:50] if raw_inv else hostname[:50]
        if Workstation.objects.filter(inventory_number=inventory_number).exists():
            return JsonResponse(
                {
                    "status": "error",
                    "detail": f"Workstation with inventory_number '{inventory_number}' already exists",
                },
                status=400,
            )
        workstation = Workstation.objects.create(
            hostname=hostname,
            inventory_number=inventory_number,
            ip_address=valid_ip or "127.0.0.1",
            os_name=str(payload.get("os_name") or "Unknown OS")[:100],
            department=default_dept,
            last_seen_at=timezone.now(),
        )
    else:
        update_fields = ["last_seen_at"]
        workstation.last_seen_at = timezone.now()
        if valid_ip:
            workstation.ip_address = valid_ip
            update_fields.append("ip_address")
        if payload.get("os_name"):
            workstation.os_name = str(payload["os_name"])[:100]
            update_fields.append("os_name")
        workstation.save(update_fields=update_fields)

    default_vendor, _ = Vendor.objects.get_or_create(
        name="Неизвестный вендор (Автообнаружение)",
        defaults={"country": "Не указана"},
    )
    default_category, _ = SoftwareCategory.objects.get_or_create(
        code="MISC",
        defaults={"name": "Прикладное ПО"},
    )

    confirmed = 0
    newly_allocated = 0
    unlicensed_detected = 0
    seen_pairs = set()
    seen_product_ids = set()
    today = date.today()

    for item in installed_list:
        if not isinstance(item, dict):
            continue
        sw_name = str(item.get("name") or "").strip()[:200]
        sw_version = str(item.get("version") or "1.0").strip()[:50]
        if not sw_name:
            continue

        pair_key = (sw_name.lower(), sw_version.lower())
        if pair_key in seen_pairs:
            continue
        seen_pairs.add(pair_key)

        product = SoftwareProduct.objects.filter(name__iexact=sw_name, version__iexact=sw_version).first()
        if not product:
            product = SoftwareProduct.objects.create(
                name=sw_name,
                version=sw_version,
                vendor=default_vendor,
                category=default_category,
            )
        seen_product_ids.add(product.pk)

        with transaction.atomic():
            existing = (
                Installation.objects.select_for_update()
                .filter(
                    workstation=workstation,
                    software_product=product,
                    is_active=True,
                )
                .first()
            )

            if existing and existing.license_id is not None:
                confirmed += 1
                continue

            free_license = None
            if workstation.status != Workstation.Status.DECOMMISSIONED:
                candidate_licenses = (
                    License.objects.select_for_update()
                    .filter(
                        software_product=product,
                        lifecycle_stage__in=[
                            License.LifecycleStage.ACTIVE,
                            License.LifecycleStage.RESERVE,
                            License.LifecycleStage.EXPIRING,
                        ],
                    )
                    .filter(Q(expiration_date__isnull=True) | Q(expiration_date__gte=today))
                    .annotate(
                        stage_priority=Case(
                            When(lifecycle_stage=License.LifecycleStage.ACTIVE, then=Value(1)),
                            When(lifecycle_stage=License.LifecycleStage.RESERVE, then=Value(2)),
                            When(lifecycle_stage=License.LifecycleStage.EXPIRING, then=Value(3)),
                            default=Value(9),
                            output_field=IntegerField(),
                        )
                    )
                    .order_by("stage_priority", "expiration_date", "id")
                )
                free_license = next(
                    (lic for lic in candidate_licenses if lic.installations.filter(is_active=True).count() < lic.total_seats),
                    None,
                )

            if free_license:
                allocate_license_to_workstation(
                    license_obj=free_license,
                    workstation=workstation,
                    discovered_by_agent=True,
                )
                newly_allocated += 1
            else:
                if existing is None:
                    inst = Installation.objects.create(
                        workstation=workstation,
                        software_product=product,
                        license=None,
                        installed_at=today,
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

    reconciled_removed = 0
    if payload.get("full_snapshot") is True:
        with transaction.atomic():
            stale_installations = (
                Installation.objects.select_for_update()
                .select_related("license")
                .filter(workstation=workstation, is_active=True)
                .exclude(software_product_id__in=seen_product_ids)
            )
            for stale in stale_installations:
                stale.is_active = False
                stale.uninstalled_at = today
                stale.save(update_fields=["is_active", "uninstalled_at"])
                reconciled_removed += 1
                log_lifecycle_event(
                    entity_type="Installation",
                    entity_id=stale.pk,
                    entity_repr=str(stale),
                    previous_state="ACTIVE",
                    new_state="AGENT_UNINSTALLED",
                    comment=f"ПО отсутствует в полном снимке инвентаризации станции {workstation.hostname}.",
                )

    return JsonResponse(
        {
            "status": "ok",
            "workstation": workstation.hostname,
            "confirmed_installations": confirmed,
            "newly_allocated_licenses": newly_allocated,
            "unlicensed_detected": unlicensed_detected,
            "reconciled_removed": reconciled_removed,
        }
    )