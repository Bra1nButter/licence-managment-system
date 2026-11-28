from collections import defaultdict
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from apps.catalog.models import SoftwareProduct, Workstation
from apps.core.decorators import role_required
from apps.core.models import Employee, LifecycleLog
from apps.licenses.models import Installation, License, SoftwareRequest
from apps.licenses.services import (
    allocate_license_to_workstation,
    approve_software_request,
    deactivate_installation,
    execute_reharvesting,
    fulfill_software_request,
    get_allowed_next_stages,
    refresh_expiring_licenses,
    reject_software_request,
    transition_license_stage,
)
from apps.reports.services import (
    calculate_economic_effect,
    generate_commissioning_pdf,
    generate_compliance_excel,
    get_dashboard_metrics,
    get_employee_dashboard_metrics,
)

ALL_ROLES = (
    Employee.Role.ADMIN,
    Employee.Role.IT_ASSET_MANAGER,
    Employee.Role.FINANCE_MANAGER,
    Employee.Role.EMPLOYEE,
)
ANALYTICS_ROLES = (
    Employee.Role.ADMIN,
    Employee.Role.IT_ASSET_MANAGER,
    Employee.Role.FINANCE_MANAGER,
)
SAM_ROLES = (
    Employee.Role.ADMIN,
    Employee.Role.IT_ASSET_MANAGER,
)


def _parse_float(raw_value, default: float, label: str, errors: list[str], *, min_value: float = 0.0) -> float:
    if raw_value is None or str(raw_value).strip() == "":
        return default
    normalized = str(raw_value).strip().replace(" ", "").replace("\u00a0", "").replace(",", ".")
    try:
        value = float(normalized)
    except ValueError:
        errors.append(f"Некорректное числовое значение для поля «{label}»: «{raw_value}». Применено значение по умолчанию.")
        return default
    if value < min_value:
        errors.append(f"Значение поля «{label}» не может быть меньше {min_value}. Применено значение по умолчанию.")
        return default
    return value


@role_required(*ALL_ROLES)
def dashboard_view(request):
    if request.current_role == Employee.Role.EMPLOYEE:
        context = get_employee_dashboard_metrics(request.current_employee)
        return render(request, "reports/dashboard_employee.html", context)
    metrics = get_dashboard_metrics()
    return render(request, "reports/dashboard.html", metrics)


@role_required(*ANALYTICS_ROLES)
def license_list_view(request):
    stage_filter = request.GET.get("stage", "")
    domestic_filter = request.GET.get("domestic", "")

    qs = (
        License.objects.select_related(
            "software_product",
            "software_product__vendor",
            "license_type",
            "contract",
        )
        .annotate(active_seats_count=Count("installations", filter=Q(installations__is_active=True)))
    )
    if stage_filter:
        qs = qs.filter(lifecycle_stage=stage_filter)
    if domestic_filter == "1":
        qs = qs.filter(software_product__is_domestic_registry=True)

    licenses = list(qs)
    for lic in licenses:
        lic.allowed_next_stages = get_allowed_next_stages(lic)

    allocatable_licenses = [
        lic
        for lic in licenses
        if lic.lifecycle_stage in (
            License.LifecycleStage.PURCHASED,
            License.LifecycleStage.RESERVE,
            License.LifecycleStage.ACTIVE,
            License.LifecycleStage.EXPIRING,
        )
        and lic.available_seats > 0
    ]

    context = {
        "licenses": licenses,
        "allocatable_licenses": allocatable_licenses,
        "workstations": Workstation.objects.filter(status=Workstation.Status.ACTIVE).order_by("hostname"),
        "stages": License.LifecycleStage.choices,
        "current_stage": stage_filter,
        "current_domestic": domestic_filter,
    }
    return render(request, "reports/licenses.html", context)


@role_required(*SAM_ROLES)
@require_POST
def license_transition_view(request, pk: int):
    lic = get_object_or_404(License, pk=pk)
    new_stage = request.POST.get("new_stage", "")
    comment = request.POST.get("comment", "").strip() or "Ручной перевод этапа через веб-интерфейс"
    try:
        transition_license_stage(
            lic,
            new_stage=new_stage,
            actor=request.current_employee,
            comment=comment,
        )
        messages.success(
            request,
            f"Этап ЖЦ для {lic.license_key} успешно изменен на «{lic.get_lifecycle_stage_display()}».",
        )
    except ValidationError as exc:
        messages.error(request, "; ".join(exc.messages))
    return redirect("license_list")


@role_required(*SAM_ROLES)
@require_POST
def license_allocate_view(request):
    lic_id = request.POST.get("license_id")
    ws_id = request.POST.get("workstation_id")
    if not lic_id or not ws_id:
        messages.error(request, "Необходимо выбрать лицензию и рабочую станцию.")
        return redirect("license_list")

    lic = get_object_or_404(License, pk=lic_id)
    ws = get_object_or_404(Workstation, pk=ws_id)
    try:
        allocate_license_to_workstation(lic, ws, actor=request.current_employee)
        messages.success(
            request,
            f"Лицензия {lic.license_key} ({lic.software_product}) закреплена за станцией {ws.hostname}.",
        )
    except ValidationError as exc:
        messages.error(request, "; ".join(exc.messages))
    return redirect("license_list")


@role_required(*SAM_ROLES)
@require_POST
def refresh_expirations_view(request):
    stats = refresh_expiring_licenses(actor=request.current_employee)
    messages.success(
        request,
        f"Контроль сроков выполнен: переведено в «Требует продления» — {stats['expiring']}, "
        f"в «Истек срок» — {stats['expired']}.",
    )
    return redirect("license_list")


@role_required(*ANALYTICS_ROLES)
def installation_list_view(request):
    filter_mode = request.GET.get("filter", "all")
    search_query = request.GET.get("q", "").strip()

    licenses = License.objects.annotate(
        active_seats_count=Count("installations", filter=Q(installations__is_active=True))
    )
    lic_map = {lic.pk: lic for lic in licenses}

    free_licenses_by_product = defaultdict(list)
    for lic in licenses:
        if (
            lic.lifecycle_stage in (
                License.LifecycleStage.PURCHASED,
                License.LifecycleStage.RESERVE,
                License.LifecycleStage.ACTIVE,
                License.LifecycleStage.EXPIRING,
            )
            and lic.available_seats > 0
        ):
            free_licenses_by_product[lic.software_product_id].append(lic)

    qs = Installation.objects.select_related(
        "workstation",
        "workstation__department",
        "workstation__employee",
        "software_product",
        "license",
    )
    if search_query:
        qs = qs.filter(
            Q(workstation__hostname__icontains=search_query)
            | Q(workstation__inventory_number__icontains=search_query)
            | Q(software_product__name__icontains=search_query)
            | Q(license__license_key__icontains=search_query)
        )

    installations = list(qs)
    filtered_installations = []
    for inst in installations:
        if inst.license_id and inst.license_id in lic_map:
            inst.license = lic_map[inst.license_id]
        inst.available_licenses = free_licenses_by_product.get(inst.software_product_id, [])
        inst.is_reharvest_candidate = (
            inst.is_active
            and inst.license_id is not None
            and (
                inst.workstation.status == Workstation.Status.DECOMMISSIONED
                or (inst.workstation.employee and inst.workstation.employee.status == Employee.Status.DISMISSED)
            )
        )

        if filter_mode == "non_compliant" and (not inst.is_active or inst.is_compliant):
            continue
        if filter_mode == "active" and not inst.is_active:
            continue
        if filter_mode == "inactive" and inst.is_active:
            continue
        if filter_mode == "reharvest" and not inst.is_reharvest_candidate:
            continue
        filtered_installations.append(inst)

    context = {
        "installations": filtered_installations,
        "current_filter": filter_mode,
        "search_query": search_query,
    }
    return render(request, "reports/installations.html", context)


@role_required(*SAM_ROLES)
@require_POST
def trigger_reharvest_view(request):
    stats = execute_reharvesting(actor=request.current_employee)
    messages.success(
        request,
        f"Рехарвестинг выполнен: освобождено инсталляций — {stats['reclaimed_installations']}, "
        f"возвращено лицензий в резерв — {stats['returned_to_reserve']}.",
    )
    return redirect("dashboard")


@role_required(*SAM_ROLES)
@require_POST
def installation_deactivate_view(request, pk: int):
    inst = get_object_or_404(Installation, pk=pk)
    try:
        deactivate_installation(inst, actor=request.current_employee)
        messages.success(request, f"Инсталляция «{inst.software_product}» на {inst.workstation.hostname} деактивирована.")
    except ValidationError as exc:
        messages.error(request, "; ".join(exc.messages))
    return redirect("installation_list")


@role_required(*SAM_ROLES)
@require_POST
def installation_assign_license_view(request, pk: int):
    inst = get_object_or_404(Installation, pk=pk)
    lic_id = request.POST.get("license_id")
    if not lic_id:
        messages.error(request, "Не выбрана лицензия для привязки.")
        return redirect("installation_list")

    lic = get_object_or_404(License, pk=lic_id)
    if lic.software_product_id != inst.software_product_id:
        messages.error(request, "Выбранная лицензия относится к другому программному продукту.")
        return redirect("installation_list")

    try:
        allocate_license_to_workstation(lic, inst.workstation, actor=request.current_employee)
        messages.success(request, f"Лицензия {lic.license_key} привязана к установке на {inst.workstation.hostname}.")
    except ValidationError as exc:
        messages.error(request, "; ".join(exc.messages))
    return redirect("installation_list")


@role_required(*ALL_ROLES)
def request_list_view(request):
    is_regular_employee = request.current_role == Employee.Role.EMPLOYEE
    current_emp = request.current_employee

    if request.method == "POST":
        if is_regular_employee:
            if current_emp is None:
                messages.error(request, "К вашей учетной записи не привязан профиль сотрудника.")
                return redirect("request_list")
            requester = current_emp
        else:
            emp_id = request.POST.get("requester_id")
            requester = Employee.objects.filter(pk=emp_id, status=Employee.Status.ACTIVE).first() if emp_id else None

        ws_id = request.POST.get("workstation_id")
        prod_id = request.POST.get("software_product_id")
        req_type = request.POST.get("request_type", SoftwareRequest.RequestType.NEW_INSTALL)
        justification = request.POST.get("justification", "").strip()

        workstation = Workstation.objects.filter(pk=ws_id, status=Workstation.Status.ACTIVE).first() if ws_id else None
        product = SoftwareProduct.objects.filter(pk=prod_id).first() if prod_id else None

        if req_type not in SoftwareRequest.RequestType.values:
            messages.error(request, "Некорректный тип заявки.")
        elif not requester or not workstation or not product or not justification:
            messages.error(request, "Заполните все обязательные поля заявки (заявитель, станция, ПО и обоснование).")
        else:
            created_req = SoftwareRequest.objects.create(
                requester=requester,
                workstation=workstation,
                software_product=product,
                request_type=req_type,
                justification=justification,
            )
            LifecycleLog.objects.create(
                entity_type="SoftwareRequest",
                entity_id=created_req.pk,
                entity_repr=str(created_req)[:255],
                previous_state="NONE",
                new_state=SoftwareRequest.Status.NEW,
                actor=current_emp,
                comment="Регистрация заявки на ПО через веб-интерфейс",
            )
            messages.success(request, f"Заявка #{created_req.pk} на программное обеспечение успешно зарегистрирована.")
            return redirect("request_list")

    status_filter = request.GET.get("status", "")
    qs = SoftwareRequest.objects.select_related(
        "requester",
        "workstation",
        "software_product",
        "allocated_license",
        "reviewed_by",
    )
    if is_regular_employee:
        qs = qs.filter(requester=current_emp) if current_emp else qs.none()
    if status_filter:
        qs = qs.filter(status=status_filter)

    requests_list = list(qs)

    licenses = License.objects.annotate(
        active_seats_count=Count("installations", filter=Q(installations__is_active=True))
    ).filter(
        lifecycle_stage__in=[
            License.LifecycleStage.PURCHASED,
            License.LifecycleStage.RESERVE,
            License.LifecycleStage.ACTIVE,
            License.LifecycleStage.EXPIRING,
        ]
    )
    compatible_by_product = defaultdict(list)
    for lic in licenses:
        compatible_by_product[lic.software_product_id].append(lic)

    for req_item in requests_list:
        candidates = compatible_by_product.get(req_item.software_product_id, [])
        if req_item.request_type == SoftwareRequest.RequestType.RENEWAL:
            req_item.eligible_licenses = candidates
        else:
            req_item.eligible_licenses = [lic for lic in candidates if lic.available_seats > 0]

    ws_qs = Workstation.objects.filter(status=Workstation.Status.ACTIVE)
    if is_regular_employee and current_emp:
        emp_ws = ws_qs.filter(Q(employee=current_emp) | Q(department=current_emp.department))
        if emp_ws.exists():
            ws_qs = emp_ws

    context = {
        "requests": requests_list,
        "employees": Employee.objects.filter(status=Employee.Status.ACTIVE),
        "workstations": ws_qs.order_by("hostname"),
        "products": SoftwareProduct.objects.all(),
        "request_types": SoftwareRequest.RequestType.choices,
        "request_statuses": SoftwareRequest.Status.choices,
        "current_status": status_filter,
        "is_regular_employee": is_regular_employee,
    }
    return render(request, "reports/requests.html", context)


@role_required(Employee.Role.ADMIN, Employee.Role.IT_ASSET_MANAGER, Employee.Role.FINANCE_MANAGER)
@require_POST
def request_action_view(request, pk: int):
    req_obj = get_object_or_404(SoftwareRequest, pk=pk)
    action = request.POST.get("action", "")
    actor = request.current_employee

    try:
        if action == "approve":
            approve_software_request(req_obj, reviewer=actor)
            messages.success(request, f"Заявка #{req_obj.pk} согласована.")
        elif action == "reject":
            reason = request.POST.get("reason", "").strip()
            reject_software_request(req_obj, reviewer=actor, reason=reason)
            messages.warning(request, f"Заявка #{req_obj.pk} отклонена.")
        elif action == "fulfill":
            if request.current_role not in SAM_ROLES:
                return render(
                    request,
                    "403.html",
                    {
                        "required_roles": [Employee.Role(r).label for r in SAM_ROLES],
                        "current_role_label": Employee.Role(request.current_role).label,
                    },
                    status=403,
                )
            lic_id = request.POST.get("license_id")
            if not lic_id:
                raise ValidationError("Необходимо выбрать лицензию для выдачи по заявке.")
            lic = get_object_or_404(License, pk=lic_id)
            fulfill_software_request(req_obj, lic, reviewer=actor)
            messages.success(
                request,
                f"Заявка #{req_obj.pk} выполнена. Лицензия {lic.license_key} закреплена за станцией.",
            )
        else:
            messages.error(request, "Неизвестное действие с заявкой.")
    except ValidationError as exc:
        messages.error(request, "; ".join(exc.messages))

    return redirect("request_list")


@role_required(*ANALYTICS_ROLES)
def economics_view(request):
    errors: list[str] = []
    r1 = _parse_float(request.GET.get("r1"), 1380000.0, "R1", errors, min_value=0.0)
    r2 = _parse_float(request.GET.get("r2"), 900000.0, "R2", errors, min_value=0.0)
    n_years = _parse_float(request.GET.get("n"), 1.5, "N (лет)", errors, min_value=0.1)
    dev_cost = _parse_float(request.GET.get("dev_cost"), 174000.0, "Создание ИС", errors, min_value=0.0)
    infra_cost = _parse_float(request.GET.get("infra_cost"), 162500.0, "Инфраструктура ИС", errors, min_value=0.0)

    for err in errors:
        messages.warning(request, err)

    econ = calculate_economic_effect(
        r1_annual=r1,
        r2_annual=r2,
        years_n=n_years,
        dev_cost=dev_cost,
        infra_cost=infra_cost,
    )
    return render(request, "reports/economics.html", econ)


@role_required(*ANALYTICS_ROLES)
def audit_log_view(request):
    logs = LifecycleLog.objects.select_related("actor")[:100]
    return render(request, "reports/audit.html", {"logs": logs})


@role_required(*ANALYTICS_ROLES)
def export_compliance_xlsx_view(request):
    content = generate_compliance_excel()
    response = HttpResponse(
        content,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = 'attachment; filename="softcycle_compliance_report.xlsx"'
    return response


@role_required(*ANALYTICS_ROLES)
def export_commissioning_pdf_view(request):
    content = generate_commissioning_pdf(actor=request.current_employee)
    response = HttpResponse(content, content_type="application/pdf")
    response["Content-Disposition"] = 'attachment; filename="softcycle_commissioning_act.pdf"'
    return response