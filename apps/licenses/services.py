from datetime import date
from typing import Dict, List, Optional
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q, QuerySet
from apps.catalog.models import Workstation
from apps.core.models import Employee
from apps.core.services import log_lifecycle_event
from apps.licenses.models import Installation, License, SoftwareRequest

ALLOWED_STAGE_TRANSITIONS: Dict[str, List[str]] = {
    License.LifecycleStage.PLANNED: [
        License.LifecycleStage.PURCHASED,
        License.LifecycleStage.RETIRED,
    ],
    License.LifecycleStage.PURCHASED: [
        License.LifecycleStage.RESERVE,
        License.LifecycleStage.ACTIVE,
        License.LifecycleStage.RETIRED,
    ],
    License.LifecycleStage.RESERVE: [
        License.LifecycleStage.ACTIVE,
        License.LifecycleStage.EXPIRING,
        License.LifecycleStage.EXPIRED,
        License.LifecycleStage.RETIRED,
    ],
    License.LifecycleStage.ACTIVE: [
        License.LifecycleStage.RESERVE,
        License.LifecycleStage.EXPIRING,
        License.LifecycleStage.EXPIRED,
        License.LifecycleStage.RETIRED,
    ],
    License.LifecycleStage.EXPIRING: [
        License.LifecycleStage.ACTIVE,
        License.LifecycleStage.EXPIRED,
        License.LifecycleStage.RETIRED,
    ],
    License.LifecycleStage.EXPIRED: [
        License.LifecycleStage.ACTIVE,
        License.LifecycleStage.RETIRED,
    ],
    License.LifecycleStage.RETIRED: [],
}


@transaction.atomic
def transition_license_stage(
    license_obj: License,
    new_stage: str,
    actor: Optional[Employee] = None,
    comment: str = "",
) -> License:
    """Конечный автомат (FSM) перевода лицензии на новый этап ЖЦ с записью в аудит."""
    current_stage = license_obj.lifecycle_stage
    if current_stage == new_stage:
        return license_obj

    allowed = ALLOWED_STAGE_TRANSITIONS.get(current_stage, [])
    if new_stage not in allowed:
        raise ValidationError(
            f"Недопустимый переход этапа ЖЦ: из '{current_stage}' в '{new_stage}'. "
            f"Разрешенные переходы: {', '.join(allowed) if allowed else 'нет (терминальный этап)'}."
        )

    license_obj.lifecycle_stage = new_stage
    license_obj.save(update_fields=["lifecycle_stage"])

    log_lifecycle_event(
        entity_type="License",
        entity_id=license_obj.pk,
        entity_repr=str(license_obj),
        previous_state=current_stage,
        new_state=new_stage,
        actor=actor,
        comment=comment or f"Перевод этапа жизненного цикла: {current_stage} -> {new_stage}",
    )
    return license_obj


@transaction.atomic
def refresh_expiring_licenses(reference_date: Optional[date] = None) -> Dict[str, int]:
    """Проверяет сроки действия лицензий и автоматически переводит их в EXPIRING или EXPIRED."""
    ref_date = reference_date or date.today()
    expired_count = 0
    expiring_count = 0

    candidates = License.objects.filter(
        expiration_date__isnull=False,
        lifecycle_stage__in=[
            License.LifecycleStage.RESERVE,
            License.LifecycleStage.ACTIVE,
            License.LifecycleStage.EXPIRING,
        ],
    )

    for lic in candidates:
        days_left = (lic.expiration_date - ref_date).days
        if days_left < 0 and lic.lifecycle_stage != License.LifecycleStage.EXPIRED:
            transition_license_stage(
                lic,
                License.LifecycleStage.EXPIRED,
                comment=f"Автоматический контроль сроков: лицензия истекла {lic.expiration_date}.",
            )
            expired_count += 1
        elif 0 <= days_left <= 30 and lic.lifecycle_stage == License.LifecycleStage.ACTIVE:
            transition_license_stage(
                lic,
                License.LifecycleStage.EXPIRING,
                comment=f"Автоматический контроль сроков: до окончания осталось {days_left} дн.",
            )
            expiring_count += 1

    return {"expired": expired_count, "expiring": expiring_count}


@transaction.atomic
def allocate_license_to_workstation(
    license_obj: License,
    workstation: Workstation,
    actor: Optional[Employee] = None,
    installed_at: Optional[date] = None,
) -> Installation:
    """Закрепляет лицензию за рабочей станцией с контролем квот (Compliance)."""
    if license_obj.lifecycle_stage in (
        License.LifecycleStage.EXPIRED,
        License.LifecycleStage.RETIRED,
        License.LifecycleStage.PLANNED,
    ):
        raise ValidationError(
            f"Нельзя выдать лицензию на этапе ЖЦ '{license_obj.get_lifecycle_stage_display()}'."
        )

    if license_obj.available_seats <= 0:
        raise ValidationError(
            f"Превышена квота лицензии '{license_obj.license_key}': "
            f"занято {license_obj.used_seats} из {license_obj.total_seats}."
        )

    if license_obj.lifecycle_stage in (
        License.LifecycleStage.PURCHASED,
        License.LifecycleStage.RESERVE,
    ):
        transition_license_stage(
            license_obj,
            License.LifecycleStage.ACTIVE,
            actor=actor,
            comment=f"Ввод в эксплуатацию при установке на {workstation.hostname}",
        )

    installation = Installation.objects.create(
        workstation=workstation,
        software_product=license_obj.software_product,
        license=license_obj,
        installed_at=installed_at or date.today(),
        is_active=True,
    )

    log_lifecycle_event(
        entity_type="Installation",
        entity_id=installation.pk,
        entity_repr=str(installation),
        previous_state="NONE",
        new_state="ACTIVE",
        actor=actor,
        comment=f"Лицензия {license_obj.license_key} закреплена за ПК {workstation.hostname}",
    )
    return installation


def find_reharvesting_candidates() -> QuerySet[Installation]:
    """Находит активные установки с лицензиями на списанных ПК или у уволенных сотрудников."""
    return Installation.objects.select_related(
        "workstation",
        "workstation__employee",
        "software_product",
        "license",
    ).filter(
        is_active=True,
        license__isnull=False,
    ).filter(
        Q(workstation__status=Workstation.Status.DECOMMISSIONED)
        | Q(workstation__employee__status=Employee.Status.DISMISSED)
    )


@transaction.atomic
def execute_reharvesting(actor: Optional[Employee] = None) -> Dict[str, int]:
    """Освобождает лицензии списанных ПК и уволенных сотрудников, возвращая неиспользуемые в резерв."""
    candidates = list(find_reharvesting_candidates())
    reclaimed_installations = 0
    returned_to_reserve = 0
    affected_licenses = set()

    for inst in candidates:
        inst.is_active = False
        inst.uninstalled_at = date.today()
        inst.save(update_fields=["is_active", "uninstalled_at"])
        reclaimed_installations += 1
        if inst.license_id:
            affected_licenses.add(inst.license)

        log_lifecycle_event(
            entity_type="Installation",
            entity_id=inst.pk,
            entity_repr=str(inst),
            previous_state="ACTIVE",
            new_state="REHARVESTED",
            actor=actor,
            comment="Рехарвестинг: отзыв лицензии со списанного ПК или уволенного сотрудника.",
        )

    for lic in affected_licenses:
        if lic.used_seats == 0 and lic.lifecycle_stage == License.LifecycleStage.ACTIVE:
            transition_license_stage(
                lic,
                License.LifecycleStage.RESERVE,
                actor=actor,
                comment="Рехарвестинг: все рабочие места освобождены, лицензия возвращена в резерв.",
            )
            returned_to_reserve += 1

    return {
        "reclaimed_installations": reclaimed_installations,
        "returned_to_reserve": returned_to_reserve,
    }


@transaction.atomic
def fulfill_software_request(
    request_obj: SoftwareRequest,
    license_obj: License,
    reviewer: Optional[Employee] = None,
) -> Installation:
    """Выполняет заявку сотрудника, выделяя лицензию и создавая инсталляцию."""
    if not request_obj.workstation:
        raise ValidationError("В заявке не указана целевая рабочая станция.")

    installation = allocate_license_to_workstation(
        license_obj=license_obj,
        workstation=request_obj.workstation,
        actor=reviewer,
    )
    request_obj.allocated_license = license_obj
    request_obj.reviewed_by = reviewer
    request_obj.status = SoftwareRequest.Status.FULFILLED
    request_obj.save(update_fields=["allocated_license", "reviewed_by", "status"])
    return installation