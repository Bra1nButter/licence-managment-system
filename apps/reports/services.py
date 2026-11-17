import io
import os
from datetime import date
from decimal import Decimal
from typing import Any, Dict
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from django.db.models import Sum
from apps.catalog.models import SoftwareProduct
from apps.licenses.models import Installation, License
from apps.licenses.services import find_reharvesting_candidates


def get_dashboard_metrics() -> Dict[str, Any]:
    """Формирует сводные аналитические показатели и ряды данных для графиков дашборда."""
    licenses = list(License.objects.select_related("software_product", "software_product__vendor", "license_type"))
    installations = list(
        Installation.objects.select_related("workstation", "software_product", "license").filter(is_active=True)
    )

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

    renewal_budget = sum((lic.annual_renewal_cost for lic in licenses if lic.lifecycle_stage != License.LifecycleStage.RETIRED), Decimal("0.00"))

    # Данные для графика №1: Распределение по этапам ЖЦ
    stage_counts: Dict[str, int] = {}
    for code, label in License.LifecycleStage.choices:
        stage_counts[label] = sum(1 for lic in licenses if lic.lifecycle_stage == code)

    # Данные для графика №2: Затраты по вендорам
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
    payback_years = round(total_capital_s / annual_savings, 2) if annual_savings > 0 else 0.0
    payback_months = round(payback_years * 12, 1)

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
        "table_3_3": table_3_3,
        "table_3_4": table_3_4,
        "table_3_5": table_3_5,
    }


def generate_compliance_excel() -> bytes:
    """Генерирует Excel-отчет (.xlsx) о лицензионном соответствии и бюджете продления."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Реестр лицензий и Compliance"

    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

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

    for lic in License.objects.select_related("software_product", "software_product__vendor"):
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

    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def _register_cyrillic_font() -> str:
    candidate_paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/tahoma.ttf",
    ]
    for path in candidate_paths:
        if os.path.exists(path):
            pdfmetrics.registerFont(TTFont("CyrillicFont", path))
            return "CyrillicFont"
    return "Helvetica"


def generate_commissioning_pdf() -> bytes:
    """Генерирует PDF-документ 'Акт ввода ПО в эксплуатацию и закрепления лицензий'."""
    buffer = io.BytesIO()
    font_name = _register_cyrillic_font()

    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "RussianTitle",
        parent=styles["Heading1"],
        fontName=font_name,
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

    elements = [
        Paragraph("АКТ ВВОДА ПРОГРАММНОГО ОБЕСПЕЧЕНИЯ В ЭКСПЛУАТАЦИЮ", title_style),
        Spacer(1, 8),
        Paragraph(f"Дата формирования ведомости: {date.today().strftime('%d.%m.%Y')}", normal_style),
        Paragraph("Информационная система: АИС «SoftCycle»", normal_style),
        Spacer(1, 12),
    ]

    table_data = [["№", "Рабочая станция", "Программный продукт", "Лицензионный ключ", "Статус Compliance"]]
    installations = Installation.objects.select_related("workstation", "software_product", "license").filter(is_active=True)

    for idx, inst in enumerate(installations, start=1):
        table_data.append(
            [
                str(idx),
                inst.workstation.hostname,
                str(inst.software_product),
                inst.license.license_key if inst.license else "НЕ НАЗНАЧЕНА",
                "Соответствует" if inst.is_compliant else "НАРУШЕНИЕ",
            ]
        )

    pdf_table = Table(table_data, colWidths=[28, 95, 165, 135, 95])
    pdf_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), font_name),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E78")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    elements.append(pdf_table)
    elements.append(Spacer(1, 20))
    elements.append(Paragraph("Ответственный инженер SAM: _______________________ / Волков А.И. /", normal_style))

    doc.build(elements)
    return buffer.getvalue()