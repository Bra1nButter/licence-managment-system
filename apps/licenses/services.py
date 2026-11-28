from datetime import date
from typing import Dict, List, Optional, Tuple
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


def get_allowed_next_stages(license_obj: License) -> List[Tuple[str, str]]:
    """Возвращает список допустимых следующих этапов ЖЦ (код, отображаемое имя)."""
    allowed_codes = ALLOWED_STAGE_TRANSITIONS.get(license_obj.lifecycle_stage, [])
    labels = dict(License.LifecycleStage.choices)
    return [(code, labels[code]) for code in allowed_codes if code in labels]


@transaction.atomic
def transition_license_stage(
    license_obj: License,
    new_stage: str,
    actor: Optional[Employee] = None,
    comment: str = "",
) -> License:
    """Конечный автомат (FSM) перевода лицензии на новый этап ЖЦ с записью в аудит."""
    locked_license = License.objects.select_for_update().get(pk=license_obj.pk)
    if new_stage not in License.LifecycleStage.values:
        raise ValidationError(f"Неизвестный этап жизненного цикла: '{new_stage}'.")

    current_stage = locked_license.lifecycle_stage
    if current_stage == new_stage:
        return locked_license

    allowed = ALLOWED_STAGE_TRANSITIONS.get(current_stage, [])
    if new_stage not in allowed:
        raise ValidationError(
            f"Недопустимый переход этапа ЖЦ: из '{current_stage}' в '{new_stage}'. "
            f"Разрешенные переходы: {', '.join(allowed) if allowed else 'нет (терминальный этап)'}."
        )

    if new_stage in (
        License.LifecycleStage.PLANNED,
        License.LifecycleStage.RESERVE,
        License.LifecycleStage.RETIRED,
    ):
        active_installations = locked_license.installations.filter(is_active=True).count()
        if active_installations > 0:
            raise ValidationError(
                f"Нельзя перевести лицензию в этап «{License.LifecycleStage(new_stage).label}», "
                f"пока за ней закреплено активных инсталляций: {active_installations}. "
                f"Сначала выполните рехарвестинг или деактивацию установок."
            )

    locked_license.lifecycle_stage = new_stage
    locked_license.save(update_fields=["lifecycle_stage"])
    license_obj.lifecycle_stage = new_stage

    log_lifecycle_event(
        entity_type="License",
        entity_id=locked_license.pk,
        entity_repr=str(locked_license),
        previous_state=current_stage,
        new_state=new_stage,
        actor=actor,
        comment=comment or f"Перевод этапа жизненного цикла: {current_stage} -> {new_stage}",
    )
    return locked_license


@transaction.atomic
def refresh_expiring_licenses(
    reference_date: Optional[date] = None,
    actor: Optional[Employee] = None,
) -> Dict[str, int]:
    """Проверяет сроки действия лицензий и автоматически переводит их в EXPIRING или EXPIRED."""
    ref_date = reference_date or date.today()
    expired_count = 0
    expiring_count = 0

    candidates = License.objects.select_for_update().filter(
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
                actor=actor,
                comment=f"Автоматический контроль сроков: лицензия истекла {lic.expiration_date}.",
            )
            expired_count += 1
        elif 0 <= days_left <= 30 and lic.lifecycle_stage in (
            License.LifecycleStage.ACTIVE,
            License.LifecycleStage.RESERVE,
        ):
            transition_license_stage(
                lic,
                License.LifecycleStage.EXPIRING,
                actor=actor,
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
    discovered_by_agent: bool = False,
) -> Installation:
    """Закрепляет лицензию за рабочей станцией с блокировкой квоты (Compliance)."""
    locked_license = License.objects.select_for_update().get(pk=license_obj.pk)
    locked_ws = Workstation.objects.select_for_update().get(pk=workstation.pk)

    if locked_ws.status == Workstation.Status.DECOMMISSIONED:
        raise ValidationError(
            f"Нельзя закрепить лицензию за списанной рабочей станцией '{locked_ws.hostname}'."
        )

    if locked_license.lifecycle_stage in (
        License.LifecycleStage.EXPIRED,
        License.LifecycleStage.RETIRED,
        License.LifecycleStage.PLANNED,
    ):
        raise ValidationError(
            f"Нельзя выдать лицензию на этапе ЖЦ '{locked_license.get_lifecycle_stage_display()}'."
        )

    if locked_license.expiration_date and locked_license.expiration_date < date.today():
        raise ValidationError(
            f"Срок действия лицензии '{locked_license.license_key}' истек ({locked_license.expiration_date})."
        )

    existing_active = (
        Installation.objects.select_for_update()
        .filter(
            workstation=locked_ws,
            software_product=locked_license.software_product,
            is_active=True,
        )
        .first()
    )

    if existing_active and existing_active.license_id is not None:
        raise ValidationError(
            f"На станции '{locked_ws.hostname}' уже имеется активная лицензионная установка "
            f"«{locked_license.software_product}»."
        )

    used_count = locked_license.installations.filter(is_active=True).count()
    if used_count >= locked_license.total_seats:
        raise ValidationError(
            f"Превышена квота лицензии '{locked_license.license_key}': "
            f"занято {used_count} из {locked_license.total_seats}."
        )

    if locked_license.lifecycle_stage in (
        License.LifecycleStage.PURCHASED,
        License.LifecycleStage.RESERVE,
    ):
        transition_license_stage(
            locked_license,
            License.LifecycleStage.ACTIVE,
            actor=actor,
            comment=f"Ввод в эксплуатацию при установке на {locked_ws.hostname}",
        )
        license_obj.lifecycle_stage = locked_license.lifecycle_stage

    if existing_active and existing_active.license_id is None:
        existing_active.license = locked_license
        update_fields = ["license"]
        if discovered_by_agent and not existing_active.discovered_by_agent:
            existing_active.discovered_by_agent = True
            update_fields.append("discovered_by_agent")
        existing_active.save(update_fields=update_fields)

        log_lifecycle_event(
            entity_type="Installation",
            entity_id=existing_active.pk,
            entity_repr=str(existing_active),
            previous_state="UNLICENSED",
            new_state="ACTIVE",
            actor=actor,
            comment=f"Лицензия {locked_license.license_key} привязана к ранее обнаруженной установке на {locked_ws.hostname}",
        )
        return existing_active

    installation = Installation.objects.create(
        workstation=locked_ws,
        software_product=locked_license.software_product,
        license=locked_license,
        installed_at=installed_at or date.today(),
        is_active=True,
        discovered_by_agent=discovered_by_agent,
    )

    log_lifecycle_event(
        entity_type="Installation",
        entity_id=installation.pk,
        entity_repr=str(installation),
        previous_state="NONE",
        new_state="ACTIVE",
        actor=actor,
        comment=f"Лицензия {locked_license.license_key} закреплена за ПК {locked_ws.hostname}",
    )
    return installation


@transaction.atomic
def deactivate_installation(
    installation: Installation,
    actor: Optional[Employee] = None,
    comment: str = "",
) -> Installation:
    """Деактивирует инсталляцию ПО и при обнулении квоты возвращает лицензию в резерв."""
    locked_inst = (
        Installation.objects.select_for_update()
        .select_related("license", "workstation", "software_product")
        .get(pk=installation.pk)
    )
    if not locked_inst.is_active:
        raise ValidationError("Инсталляция уже деактивирована.")

    locked_inst.is_active = False
    locked_inst.uninstalled_at = date.today()
    locked_inst.save(update_fields=["is_active", "uninstalled_at"])

    log_lifecycle_event(
        entity_type="Installation",
        entity_id=locked_inst.pk,
        entity_repr=str(locked_inst),
        previous_state="ACTIVE",
        new_state="DEACTIVATED",
        actor=actor,
        comment=comment or f"Деинсталляция / отзыв лицензии с ПК {locked_inst.workstation.hostname}",
    )

    if locked_inst.license_id:
        lic = License.objects.select_for_update().get(pk=locked_inst.license_id)
        if lic.installations.filter(is_active=True).count() == 0 and lic.lifecycle_stage == License.LifecycleStage.ACTIVE:
            transition_license_stage(
                lic,
                License.LifecycleStage.RESERVE,
                actor=actor,
                comment="Все установки деактивированы, лицензия возвращена в резерв.",
            )

    return locked_inst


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
    candidates = list(find_reharvesting_candidates().select_for_update())
    reclaimed_installations = 0
    returned_to_reserve = 0
    affected_license_ids = set()

    for inst in candidates:
        inst.is_active = False
        inst.uninstalled_at = date.today()
        inst.save(update_fields=["is_active", "uninstalled_at"])
        reclaimed_installations += 1
        if inst.license_id:
            affected_license_ids.add(inst.license_id)

        log_lifecycle_event(
            entity_type="Installation",
            entity_id=inst.pk,
            entity_repr=str(inst),
            previous_state="ACTIVE",
            new_state="REHARVESTED",
            actor=actor,
            comment="Рехарвестинг: отзыв лицензии со списанного ПК или уволенного сотрудника.",
        )

    for lic in License.objects.select_for_update().filter(pk__in=affected_license_ids):
        if lic.installations.filter(is_active=True).count() == 0 and lic.lifecycle_stage == License.LifecycleStage.ACTIVE:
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
def approve_software_request(
    request_obj: SoftwareRequest,
    reviewer: Optional[Employee] = None,
) -> SoftwareRequest:
    """Согласует новую заявку на ПО."""
    locked_req = SoftwareRequest.objects.select_for_update().get(pk=request_obj.pk)
    if locked_req.status != SoftwareRequest.Status.NEW:
        raise ValidationError(
            f"Согласовать можно только заявку в статусе «Новая» (текущий: «{locked_req.get_status_display()}»)."
        )

    prev_status = locked_req.status
    locked_req.status = SoftwareRequest.Status.APPROVED
    locked_req.reviewed_by = reviewer
    locked_req.save(update_fields=["status", "reviewed_by"])

    log_lifecycle_event(
        entity_type="SoftwareRequest",
        entity_id=locked_req.pk,
        entity_repr=str(locked_req),
        previous_state=prev_status,
        new_state=SoftwareRequest.Status.APPROVED,
        actor=reviewer,
        comment="Заявка согласована к обеспечению лицензией.",
    )
    return locked_req


@transaction.atomic
def reject_software_request(
    request_obj: SoftwareRequest,
    reviewer: Optional[Employee] = None,
    reason: str = "",
) -> SoftwareRequest:
    """Отклоняет заявку на ПО."""
    locked_req = SoftwareRequest.objects.select_for_update().get(pk=request_obj.pk)
    if locked_req.status not in (SoftwareRequest.Status.NEW, SoftwareRequest.Status.APPROVED):
        raise ValidationError(
            f"Нельзя отклонить заявку в статусе «{locked_req.get_status_display()}»."
        )

    prev_status = locked_req.status
    locked_req.status = SoftwareRequest.Status.REJECTED
    locked_req.reviewed_by = reviewer
    locked_req.save(update_fields=["status", "reviewed_by"])

    log_lifecycle_event(
        entity_type="SoftwareRequest",
        entity_id=locked_req.pk,
        entity_repr=str(locked_req),
        previous_state=prev_status,
        new_state=SoftwareRequest.Status.REJECTED,
        actor=reviewer,
        comment=reason or "Заявка отклонена при рассмотрении.",
    )
    return locked_req


@transaction.atomic
def fulfill_software_request(
    request_obj: SoftwareRequest,
    license_obj: License,
    reviewer: Optional[Employee] = None,
) -> Installation:
    """Выполняет заявку сотрудника, выделяя лицензию и фиксируя инсталляцию/продление."""
    locked_req = SoftwareRequest.objects.select_for_update().select_related(
        "workstation", "software_product"
    ).get(pk=request_obj.pk)

    if locked_req.status not in (SoftwareRequest.Status.NEW, SoftwareRequest.Status.APPROVED):
        raise ValidationError(
            f"Нельзя выполнить заявку в статусе «{locked_req.get_status_display()}»."
        )

    if not locked_req.workstation:
        raise ValidationError("В заявке не указана целевая рабочая станция.")

    if license_obj.software_product_id != locked_req.software_product_id:
        raise ValidationError(
            f"Выбранная лицензия ({license_obj.software_product}) не соответствует "
            f"запрошенному продукту ({locked_req.software_product})."
        )

    prev_status = locked_req.status
    existing_active = (
        Installation.objects.select_for_update()
        .filter(
            workstation=locked_req.workstation,
            software_product=locked_req.software_product,
            is_active=True,
        )
        .first()
    )

    if locked_req.request_type == SoftwareRequest.RequestType.RENEWAL and existing_active:
        locked_lic = License.objects.select_for_update().get(pk=license_obj.pk)
        if locked_lic.lifecycle_stage in (
            License.LifecycleStage.EXPIRED,
            License.LifecycleStage.RETIRED,
            License.LifecycleStage.PLANNED,
        ):
            raise ValidationError(
                f"Нельзя выполнить продление по лицензии на этапе ЖЦ '{locked_lic.get_lifecycle_stage_display()}'."
            )
        if locked_lic.expiration_date and locked_lic.expiration_date < date.today():
            raise ValidationError(
                f"Срок действия выбранной лицензии '{locked_lic.license_key}' истек ({locked_lic.expiration_date})."
            )

        if existing_active.license_id == locked_lic.pk:
            if locked_lic.lifecycle_stage == License.LifecycleStage.EXPIRING:
                transition_license_stage(
                    locked_lic,
                    License.LifecycleStage.ACTIVE,
                    actor=reviewer,
                    comment=f"Продление лицензии по заявке #{locked_req.pk}",
                )
            installation = existing_active
        else:
            if locked_lic.installations.filter(is_active=True).count() >= locked_lic.total_seats:
                raise ValidationError(
                    f"Превышена квота лицензии '{locked_lic.license_key}'."
                )
            old_license_id = existing_active.license_id
            if locked_lic.lifecycle_stage in (
                License.LifecycleStage.PURCHASED,
                License.LifecycleStage.RESERVE,
            ):
                transition_license_stage(
                    locked_lic,
                    License.LifecycleStage.ACTIVE,
                    actor=reviewer,
                    comment=f"Ввод в эксплуатацию по заявке на продление #{locked_req.pk}",
                )
            existing_active.license = locked_lic
            existing_active.save(update_fields=["license"])
            installation = existing_active

            if old_license_id:
                old_lic = License.objects.select_for_update().get(pk=old_license_id)
                if (
                    old_lic.installations.filter(is_active=True).count() == 0
                    and old_lic.lifecycle_stage == License.LifecycleStage.ACTIVE
                ):
                    transition_license_stage(
                        old_lic,
                        License.LifecycleStage.RESERVE,
                        actor=reviewer,
                        comment=f"Освобождение предыдущей лицензии при продлении по заявке #{locked_req.pk}",
                    )
    else:
        installation = allocate_license_to_workstation(
            license_obj=license_obj,
            workstation=locked_req.workstation,
            actor=reviewer,
        )

    locked_req.allocated_license = license_obj
    locked_req.reviewed_by = reviewer
    locked_req.status = SoftwareRequest.Status.FULFILLED
    locked_req.save(update_fields=["allocated_license", "reviewed_by", "status"])

    log_lifecycle_event(
        entity_type="SoftwareRequest",
        entity_id=locked_req.pk,
        entity_repr=str(locked_req),
        previous_state=prev_status,
        new_state=SoftwareRequest.Status.FULFILLED,
        actor=reviewer,
        comment=f"Заявка выполнена, выделена лицензия {license_obj.license_key}",
    )
    return installation