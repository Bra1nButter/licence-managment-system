import io
import os
from datetime import date
from decimal import Decimal
from typing import Any, Dict, Optional, Tuple
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from django.db.models import Count, Q, Sum
from apps.catalog.models import SoftwareProduct, Workstation
from apps.core.models import Employee
from apps.licenses.models import Installation, License, SoftwareRequest
from apps.licenses.services import find_reharvesting_candidates


def get_dashboard_metrics() -> Dict[str, Any]:
    """Формирует сводные аналитические показатели и ряды данных для графиков дашборда."""
    licenses = list(
        License.objects.select_related("software_product", "software_product__vendor", "license_type")
        .annotate(active_seats_count=Count("installations", filter=Q(installations__is_active=True)))
    )
    lic_map = {lic.pk: lic for lic in licenses}

    installations = list(
        Installation.objects.select_related("workstation", "software_product", "license")
        .filter(is_active=True)
    )
    for inst in installations:
        if inst.license_id and inst.license_id in lic_map:
            inst.license = lic_map[inst.license_id]

    total_licenses = len(licenses)
    total_seats = sum(lic.total_seats for lic in licenses)
    used_seats = sum(lic.used_seats for lic in licenses)
    expiring_licenses = [
        lic for lic in licenses if lic.lifecycle_stage in (License.LifecycleStage.EXPIRING, License.LifecycleStage.EXPIRED)
    ]
    non_compliant_installations = [inst for inst in installations if not inst.is_compliant]
    reharvest_candidates = list(find_reharvesting_candidates())

    total_products = SoftwareProduct.objects.count()
    domestic_products = SoftwareProduct.objects.filter(is_domestic_registry=True).count()
    domestic_share = int(round((domestic_products / total_products) * 100)) if total_products else 0

    renewal_budget = sum(
        (lic.annual_renewal_cost for lic in licenses if lic.lifecycle_stage != License.LifecycleStage.RETIRED),
        Decimal("0.00"),
    )

    stage_counts: Dict[str, int] = {}
    for code, label in License.LifecycleStage.choices:
        stage_counts[label] = sum(1 for lic in licenses if lic.lifecycle_stage == code)

    vendor_costs_qs = (
        License.objects.values("software_product__vendor__name")
        .annotate(total_cost=Sum("unit_cost"))
        .order_by("-total_cost")
    )
    vendor_labels = [row["software_product__vendor__name"] for row in vendor_costs_qs]
    vendor_values = [float(row["total_cost"] or 0) for row in vendor_costs_qs]

    return {
        "total_licenses": total_licenses,
        "total_seats": total_seats,
        "used_seats": used_seats,
        "expiring_count": len(expiring_licenses),
        "non_compliant_count": len(non_compliant_installations),
        "reharvest_count": len(reharvest_candidates),
        "domestic_share": domestic_share,
        "renewal_budget": renewal_budget,
        "expiring_licenses": expiring_licenses,
        "reharvest_candidates": reharvest_candidates,
        "stage_labels": list(stage_counts.keys()),
        "stage_values": list(stage_counts.values()),
        "vendor_labels": vendor_labels,
        "vendor_values": vendor_values,
    }


def get_employee_dashboard_metrics(employee: Optional[Employee]) -> Dict[str, Any]:
    """Формирует сводку рабочего места для пользователя с ролью 'Сотрудник'."""
    if employee is None:
        return {
            "workstations": [],
            "installations": [],
            "requests": [],
        }

    workstations = list(
        Workstation.objects.select_related("department")
        .filter(employee=employee)
        .order_by("hostname")
    )
    installations = list(
        Installation.objects.select_related("workstation", "software_product", "license")
        .filter(workstation__employee=employee, is_active=True)
        .order_by("workstation__hostname", "software_product__name")
    )
    requests = list(
        SoftwareRequest.objects.select_related("workstation", "software_product", "allocated_license")
        .filter(requester=employee)
        .order_by("-created_at")[:10]
    )
    return {
        "workstations": workstations,
        "installations": installations,
        "requests": requests,
    }


def calculate_economic_effect(
    r1_annual: float = 1380000.0,
    r2_annual: float = 900000.0,
    years_n: float = 1.5,
    dev_cost: float = 174000.0,
    infra_cost: float = 162500.0,
) -> Dict[str, Any]:
    """
    Расчет экономической эффективности внедрения АИС по методике курсовой работы (п. 3.6):
    E = (R1 - R2) * N - S
    """
    total_capital_s = dev_cost + infra_cost
    annual_savings = r1_annual - r2_annual
    economic_effect_e = annual_savings * years_n - total_capital_s

    if annual_savings > 0:
        payback_years: Optional[float] = round(total_capital_s / annual_savings, 2)
        payback_months: Optional[float] = round(payback_years * 12, 1)
    else:
        payback_years = None
        payback_months = None

    table_3_3 = [
        {"num": 1, "name": "Разработка и настройка АИС «SoftCycle»", "monthly": 7000, "annual": 84000},
        {"num": 2, "name": "Обучение персонала ИТ-службы и бухгалтерии", "monthly": 2500, "annual": 30000},
        {"num": 3, "name": "Сопровождение и поддержка системы", "monthly": 5000, "annual": 60000},
    ]
    table_3_4 = [
        {"num": 1, "name": "Сервер приложений и СУБД (Docker Host)", "qty": 1, "price": 55000, "total": 55000},
        {"num": 2, "name": "АРМ инженера по учету ПО (ПК)", "qty": 2, "price": 22000, "total": 44000},
        {"num": 3, "name": "Серверная и клиентские ОС", "qty": 3, "price": 8000, "total": 24000},
        {"num": 4, "name": "Средства антивирусной защиты", "qty": 3, "price": 2500, "total": 7500},
        {"num": 5, "name": "Лазерный принтер (печать актов)", "qty": 1, "price": 8000, "total": 8000},
        {"num": 6, "name": "Сканер штрих-кодов / документов", "qty": 1, "price": 3000, "total": 3000},
        {"num": 7, "name": "Монтаж и настройка ЛВС", "qty": 1, "price": 21000, "total": 21000},
    ]
    table_3_5 = [
        {"num": 1, "role": "Инженер-программист / Администратор ИС", "qty": 1, "salary": 35000, "annual": 420000, "total": 420000},
        {"num": 2, "role": "Специалист по учету лицензий (Регистратор SAM)", "qty": 2, "salary": 20000, "annual": 240000, "total": 480000},
    ]

    return {
        "r1_annual": r1_annual,
        "r2_annual": r2_annual,
        "years_n": years_n,
        "dev_cost": dev_cost,
        "infra_cost": infra_cost,
        "total_capital_s": total_capital_s,
        "annual_savings": annual_savings,
        "economic_effect_e": economic_effect_e,
        "payback_years": payback_years,
        "payback_months": payback_months,
        "is_profitable": economic_effect_e > 0,
        "table_3_3": table_3_3,
        "table_3_4": table_3_4,
        "table_3_5": table_3_5,
    }


def generate_compliance_excel() -> bytes:
    """Генерирует Excel-отчет (.xlsx) с реестром лицензий и ведомостью нарушений Compliance."""
    wb = openpyxl.Workbook()
    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    alert_fill = PatternFill(start_color="FDE8E8", end_color="FDE8E8", fill_type="solid")

    # Лист 1: Реестр лицензий
    ws = wb.active
    ws.title = "Реестр лицензий"
    headers = [
        "ID",
        "Программный продукт",
        "Вендор",
        "Реестр РФ",
        "Лицензионный ключ",
        "Этап ЖЦ",
        "Квота (мест)",
        "Занято",
        "Свободно",
        "Дата окончания",
        "Стоимость продления (руб.)",
    ]
    ws.append(headers)
    for col_num in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_num)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    licenses = list(
        License.objects.select_related("software_product", "software_product__vendor")
        .annotate(active_seats_count=Count("installations", filter=Q(installations__is_active=True)))
    )
    lic_map = {lic.pk: lic for lic in licenses}

    for lic in licenses:
        ws.append(
            [
                lic.pk,
                str(lic.software_product),
                lic.software_product.vendor.name,
                "Да" if lic.software_product.is_domestic_registry else "Нет",
                lic.license_key,
                lic.get_lifecycle_stage_display(),
                lic.total_seats,
                lic.used_seats,
                lic.available_seats,
                lic.expiration_date.strftime("%d.%m.%Y") if lic.expiration_date else "Бессрочно",
                float(lic.annual_renewal_cost),
            ]
        )

    for col in ws.columns:
        max_len = max(len(str(cell.value or "")) for cell in col)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 42)

    # Лист 2: Инсталляции и нарушения Compliance
    ws_inst = wb.create_sheet(title="Инсталляции и Compliance")
    inst_headers = [
        "ID",
        "Рабочая станция",
        "Подразделение",
        "Сотрудник",
        "Программный продукт",
        "Ключ лицензии",
        "Источник",
        "Активна",
        "Статус Compliance",
    ]
    ws_inst.append(inst_headers)
    for col_num in range(1, len(inst_headers) + 1):
        cell = ws_inst.cell(row=1, column=col_num)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    installations = Installation.objects.select_related(
        "workstation",
        "workstation__department",
        "workstation__employee",
        "software_product",
        "license",
    )
    for row_idx, inst in enumerate(installations, start=2):
        if inst.license_id and inst.license_id in lic_map:
            inst.license = lic_map[inst.license_id]

        if not inst.is_active:
            status_text = "Деактивирована (Возврат)"
        elif inst.is_compliant:
            status_text = "Соответствует"
        else:
            status_text = "НАРУШЕНИЕ COMPLIANCE"

        ws_inst.append(
            [
                inst.pk,
                inst.workstation.hostname,
                inst.workstation.department.name,
                inst.workstation.employee.full_name if inst.workstation.employee else "Не закреплен",
                str(inst.software_product),
                inst.license.license_key if inst.license else "ОТСУТСТВУЕТ",
                "Python-Агент" if inst.discovered_by_agent else "Вручную / Заявка",
                "Да" if inst.is_active else "Нет",
                status_text,
            ]
        )
        if inst.is_active and not inst.is_compliant:
            for col_num in range(1, len(inst_headers) + 1):
                ws_inst.cell(row=row_idx, column=col_num).fill = alert_fill

    for col in ws_inst.columns:
        max_len = max(len(str(cell.value or "")) for cell in col)
        ws_inst.column_dimensions[col[0].column_letter].width = min(max_len + 4, 42)

    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def _register_cyrillic_fonts() -> Tuple[str, str]:
    registered = set(pdfmetrics.getRegisteredFontNames())
    if "CyrillicFont" in registered:
        bold_name = "CyrillicFontBold" if "CyrillicFontBold" in registered else "CyrillicFont"
        return "CyrillicFont", bold_name

    regular_candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/tahoma.ttf",
    ]
    bold_candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/tahomabd.ttf",
    ]

    regular_name = "Helvetica"
    for path in regular_candidates:
        if os.path.exists(path):
            pdfmetrics.registerFont(TTFont("CyrillicFont", path))
            regular_name = "CyrillicFont"
            break

    bold_name = regular_name
    if regular_name == "CyrillicFont":
        for path in bold_candidates:
            if os.path.exists(path):
                pdfmetrics.registerFont(TTFont("CyrillicFontBold", path))
                bold_name = "CyrillicFontBold"
                break

    return regular_name, bold_name


def _resolve_signatory_name(actor: Optional[Employee]) -> str:
    if actor and actor.full_name:
        return actor.full_name
    sam_emp = (
        Employee.objects.filter(
            status=Employee.Status.ACTIVE,
            role__in=[Employee.Role.IT_ASSET_MANAGER, Employee.Role.ADMIN],
        )
        .order_by("id")
        .first()
    )
    if sam_emp:
        return sam_emp.full_name
    return "Ответственный специалист SAM"


def generate_commissioning_pdf(actor: Optional[Employee] = None) -> bytes:
    """Генерирует PDF-документ 'Акт ввода ПО в эксплуатацию и закрепления лицензий'."""
    buffer = io.BytesIO()
    font_name, bold_font_name = _register_cyrillic_fonts()
    signatory_name = _resolve_signatory_name(actor)

    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "RussianTitle",
        parent=styles["Heading1"],
        fontName=bold_font_name,
        fontSize=14,
        leading=18,
        alignment=1,
    )
    normal_style = ParagraphStyle(
        "RussianNormal",
        parent=styles["Normal"],
        fontName=font_name,
        fontSize=10,
        leading=13,
    )
    header_cell_style = ParagraphStyle(
        "RussianTableHeader",
        parent=styles["Normal"],
        fontName=bold_font_name,
        fontSize=8,
        leading=10,
        textColor=colors.whitesmoke,
    )
    cell_style = ParagraphStyle(
        "RussianTableCell",
        parent=styles["Normal"],
        fontName=font_name,
        fontSize=8,
        leading=10,
    )

    elements = [
        Paragraph("АКТ ВВОДА ПРОГРАММНОГО ОБЕСПЕЧЕНИЯ В ЭКСПЛУАТАЦИЮ", title_style),
        Spacer(1, 8),
        Paragraph(f"Дата формирования ведомости: {date.today().strftime('%d.%m.%Y')}", normal_style),
        Paragraph("Информационная система: АИС «SoftCycle»", normal_style),
        Spacer(1, 12),
    ]

    table_data = [
        [
            Paragraph("№", header_cell_style),
            Paragraph("Рабочая станция", header_cell_style),
            Paragraph("Программный продукт", header_cell_style),
            Paragraph("Лицензионный ключ", header_cell_style),
            Paragraph("Статус Compliance", header_cell_style),
        ]
    ]

    licenses = License.objects.annotate(
        active_seats_count=Count("installations", filter=Q(installations__is_active=True))
    )
    lic_map = {lic.pk: lic for lic in licenses}

    installations = Installation.objects.select_related(
        "workstation", "software_product", "license"
    ).filter(is_active=True)

    for idx, inst in enumerate(installations, start=1):
        if inst.license_id and inst.license_id in lic_map:
            inst.license = lic_map[inst.license_id]

        table_data.append(
            [
                Paragraph(str(idx), cell_style),
                Paragraph(inst.workstation.hostname, cell_style),
                Paragraph(str(inst.software_product), cell_style),
                Paragraph(inst.license.license_key if inst.license else "НЕ НАЗНАЧЕНА", cell_style),
                Paragraph("Соответствует" if inst.is_compliant else "НАРУШЕНИЕ", cell_style),
            ]
        )

    pdf_table = Table(table_data, colWidths=[28, 95, 165, 135, 95], repeatRows=1)
    pdf_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E78")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(pdf_table)
    elements.append(Spacer(1, 20))
    elements.append(Paragraph(f"Ответственный специалист SAM: _______________________ / {signatory_name} /", normal_style))

    doc.build(elements)
    return buffer.getvalue()