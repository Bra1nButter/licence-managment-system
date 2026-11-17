from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from apps.catalog.models import SoftwareProduct, Workstation
from apps.core.models import Employee, LifecycleLog
from apps.licenses.models import Installation, License, SoftwareRequest
from apps.licenses.services import execute_reharvesting, transition_license_stage
from apps.reports.services import (
    calculate_economic_effect,
    generate_commissioning_pdf,
    generate_compliance_excel,
    get_dashboard_metrics,
)


def dashboard_view(request):
    metrics = get_dashboard_metrics()
    return render(request, "reports/dashboard.html", metrics)


def license_list_view(request):
    stage_filter = request.GET.get("stage", "")
    domestic_filter = request.GET.get("domestic", "")

    qs = License.objects.select_related(
        "software_product",
        "software_product__vendor",
        "license_type",
        "contract",
    )
    if stage_filter:
        qs = qs.filter(lifecycle_stage=stage_filter)
    if domestic_filter == "1":
        qs = qs.filter(software_product__is_domestic_registry=True)

    context = {
        "licenses": qs,
        "stages": License.LifecycleStage.choices,
        "current_stage": stage_filter,
        "current_domestic": domestic_filter,
    }
    return render(request, "reports/licenses.html", context)


@require_POST
def license_transition_view(request, pk: int):
    lic = get_object_or_404(License, pk=pk)
    new_stage = request.POST.get("new_stage", "")
    comment = request.POST.get("comment", "Ручной перевод этапа через веб-интерфейс")
    try:
        transition_license_stage(lic, new_stage=new_stage, comment=comment)
        messages.success(request, f"Этап ЖЦ для {lic.license_key} успешно изменен на «{lic.get_lifecycle_stage_display()}».")
    except ValidationError as exc:
        messages.error(request, "; ".join(exc.messages))
    return redirect("license_list")


def installation_list_view(request):
    installations = Installation.objects.select_related(
        "workstation",
        "workstation__department",
        "workstation__employee",
        "software_product",
        "license",
    )
    return render(request, "reports/installations.html", {"installations": installations})


@require_POST
def trigger_reharvest_view(request):
    stats = execute_reharvesting()
    messages.success(
        request,
        f"Рехарвестинг выполнен: освобождено инсталляций — {stats['reclaimed_installations']}, "
        f"возвращено лицензий в резерв — {stats['returned_to_reserve']}.",
    )
    return redirect("dashboard")


def request_list_view(request):
    if request.method == "POST":
        emp_id = request.POST.get("requester_id")
        ws_id = request.POST.get("workstation_id")
        prod_id = request.POST.get("software_product_id")
        req_type = request.POST.get("request_type", SoftwareRequest.RequestType.NEW_INSTALL)
        justification = request.POST.get("justification", "").strip()

        if emp_id and prod_id and justification:
            SoftwareRequest.objects.create(
                requester_id=emp_id,
                workstation_id=ws_id or None,
                software_product_id=prod_id,
                request_type=req_type,
                justification=justification,
            )
            messages.success(request, "Заявка на программное обеспечение успешно зарегистрирована.")
            return redirect("request_list")

    context = {
        "requests": SoftwareRequest.objects.select_related(
            "requester", "workstation", "software_product", "allocated_license"
        ),
        "employees": Employee.objects.filter(status=Employee.Status.ACTIVE),
        "workstations": Workstation.objects.filter(status=Workstation.Status.ACTIVE),
        "products": SoftwareProduct.objects.all(),
        "request_types": SoftwareRequest.RequestType.choices,
    }
    return render(request, "reports/requests.html", context)


def economics_view(request):
    r1 = float(request.GET.get("r1", 1380000))
    r2 = float(request.GET.get("r2", 900000))
    n_years = float(request.GET.get("n", 1.5))
    econ = calculate_economic_effect(r1_annual=r1, r2_annual=r2, years_n=n_years)
    return render(request, "reports/economics.html", econ)


def audit_log_view(request):
    logs = LifecycleLog.objects.select_related("actor")[:100]
    return render(request, "reports/audit.html", {"logs": logs})


def export_compliance_xlsx_view(request):
    content = generate_compliance_excel()
    response = HttpResponse(
        content,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = 'attachment; filename="softcycle_compliance_report.xlsx"'
    return response


def export_commissioning_pdf_view(request):
    content = generate_commissioning_pdf()
    response = HttpResponse(content, content_type="application/pdf")
    response["Content-Disposition"] = 'attachment; filename="softcycle_commissioning_act.pdf"'
    return response