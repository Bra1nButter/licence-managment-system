import json
from datetime import date, timedelta
from django.conf import settings
from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from apps.catalog.models import (
    LicenseType,
    SoftwareCategory,
    SoftwareProduct,
    Vendor,
    Workstation,
)
from apps.core.models import Department, Employee, LifecycleLog
from apps.licenses.models import Installation, License, SoftwareRequest
from apps.licenses.services import (
    allocate_license_to_workstation,
    approve_software_request,
    deactivate_installation,
    execute_reharvesting,
    fulfill_software_request,
    refresh_expiring_licenses,
    reject_software_request,
    transition_license_stage,
)


class LicenseLifecycleAndComplianceTests(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(code="IT-01", name="ИТ-отдел")
        self.dept_fin = Department.objects.create(code="FIN-02", name="Финансовый отдел")
        self.employee = Employee.objects.create(
            personnel_number="EMP-10",
            full_name="Смирнов Алексей",
            email="smirnov@enterprise.ru",
            position="Инженер",
            department=self.dept,
        )
        self.vendor = Vendor.objects.create(name="Группа Астра", country="Россия")
        self.cat = SoftwareCategory.objects.create(code="OS", name="Операционные системы")
        self.ltype = LicenseType.objects.create(code="SUB", name="Подписка", is_expirable=True)
        self.product = SoftwareProduct.objects.create(
            name="Astra Linux Special Edition",
            version="1.7",
            vendor=self.vendor,
            category=self.cat,
            is_domestic_registry=True,
        )
        self.other_product = SoftwareProduct.objects.create(
            name="МойОфис Стандартный",
            version="2.6",
            vendor=self.vendor,
            category=self.cat,
            is_domestic_registry=True,
        )
        self.ws1 = Workstation.objects.create(
            inventory_number="INV-01",
            hostname="WS-IT-01",
            os_name="Astra Linux 1.7",
            department=self.dept,
            employee=self.employee,
        )
        self.ws2 = Workstation.objects.create(
            inventory_number="INV-02",
            hostname="WS-IT-02",
            os_name="Astra Linux 1.7",
            department=self.dept,
        )

    def test_valid_and_invalid_stage_transitions(self):
        lic = License.objects.create(
            software_product=self.product,
            license_type=self.ltype,
            license_key="ASTRA-KEY-001",
            total_seats=5,
            lifecycle_stage=License.LifecycleStage.PLANNED,
        )
        transition_license_stage(lic, License.LifecycleStage.PURCHASED, actor=self.employee)
        transition_license_stage(lic, License.LifecycleStage.RESERVE, actor=self.employee)
        transition_license_stage(lic, License.LifecycleStage.ACTIVE, actor=self.employee)

        # Запрет перевода в RESERVE при наличии активной установки
        inst = allocate_license_to_workstation(lic, self.ws1, actor=self.employee)
        with self.assertRaises(ValidationError):
            transition_license_stage(lic, License.LifecycleStage.RESERVE, actor=self.employee)

        deactivate_installation(inst, actor=self.employee)
        lic.refresh_from_db()
        self.assertEqual(lic.lifecycle_stage, License.LifecycleStage.RESERVE)

        transition_license_stage(lic, License.LifecycleStage.RETIRED, actor=self.employee)
        self.assertEqual(lic.lifecycle_stage, License.LifecycleStage.RETIRED)
        self.assertGreaterEqual(LifecycleLog.objects.filter(entity_type="License", entity_id=lic.pk).count(), 4)

        with self.assertRaises(ValidationError):
            transition_license_stage(lic, License.LifecycleStage.ACTIVE)

    def test_quota_enforcement_duplicate_prevention_and_reharvesting(self):
        lic = License.objects.create(
            software_product=self.product,
            license_type=self.ltype,
            license_key="ASTRA-1SEAT",
            total_seats=1,
            lifecycle_stage=License.LifecycleStage.RESERVE,
        )
        allocate_license_to_workstation(lic, self.ws1, actor=self.employee)
        lic.refresh_from_db()
        self.assertEqual(lic.lifecycle_stage, License.LifecycleStage.ACTIVE)
        self.assertEqual(lic.available_seats, 0)

        with self.assertRaises(ValidationError):
            allocate_license_to_workstation(lic, self.ws1, actor=self.employee)

        with self.assertRaises(ValidationError):
            allocate_license_to_workstation(lic, self.ws2, actor=self.employee)

        self.employee.status = Employee.Status.DISMISSED
        self.employee.save()

        result = execute_reharvesting(actor=self.employee)
        self.assertEqual(result["reclaimed_installations"], 1)
        self.assertEqual(result["returned_to_reserve"], 1)
        lic.refresh_from_db()
        self.assertEqual(lic.lifecycle_stage, License.LifecycleStage.RESERVE)
        self.assertEqual(lic.available_seats, 1)

    def test_refresh_expiring_licenses_for_active_and_reserve(self):
        lic_active = License.objects.create(
            software_product=self.product,
            license_type=self.ltype,
            license_key="ASTRA-SOON-ACT",
            total_seats=2,
            lifecycle_stage=License.LifecycleStage.ACTIVE,
            expiration_date=date.today() + timedelta(days=12),
        )
        lic_reserve = License.objects.create(
            software_product=self.product,
            license_type=self.ltype,
            license_key="ASTRA-SOON-RES",
            total_seats=2,
            lifecycle_stage=License.LifecycleStage.RESERVE,
            expiration_date=date.today() + timedelta(days=5),
        )
        lic_old = License.objects.create(
            software_product=self.product,
            license_type=self.ltype,
            license_key="ASTRA-EXPIRED",
            total_seats=2,
            lifecycle_stage=License.LifecycleStage.ACTIVE,
            expiration_date=date.today() - timedelta(days=2),
        )
        stats = refresh_expiring_licenses()
        self.assertEqual(stats["expiring"], 2)
        self.assertEqual(stats["expired"], 1)

        lic_active.refresh_from_db()
        lic_reserve.refresh_from_db()
        lic_old.refresh_from_db()
        self.assertEqual(lic_active.lifecycle_stage, License.LifecycleStage.EXPIRING)
        self.assertEqual(lic_reserve.lifecycle_stage, License.LifecycleStage.EXPIRING)
        self.assertEqual(lic_old.lifecycle_stage, License.LifecycleStage.EXPIRED)

    def test_software_request_workflow_and_validation(self):
        lic_astra = License.objects.create(
            software_product=self.product,
            license_type=self.ltype,
            license_key="ASTRA-REQ-01",
            total_seats=2,
            lifecycle_stage=License.LifecycleStage.RESERVE,
        )
        lic_office = License.objects.create(
            software_product=self.other_product,
            license_type=self.ltype,
            license_key="OFFICE-REQ-01",
            total_seats=2,
            lifecycle_stage=License.LifecycleStage.RESERVE,
        )
        req = SoftwareRequest.objects.create(
            requester=self.employee,
            workstation=self.ws1,
            software_product=self.product,
            request_type=SoftwareRequest.RequestType.NEW_INSTALL,
            justification="Требуется для работы",
        )
        approve_software_request(req, reviewer=self.employee)
        req.refresh_from_db()
        self.assertEqual(req.status, SoftwareRequest.Status.APPROVED)

        # Ошибка при попытке выдать лицензию от другого продукта
        with self.assertRaises(ValidationError):
            fulfill_software_request(req, lic_office, reviewer=self.employee)

        inst = fulfill_software_request(req, lic_astra, reviewer=self.employee)
        req.refresh_from_db()
        self.assertEqual(req.status, SoftwareRequest.Status.FULFILLED)
        self.assertEqual(req.allocated_license, lic_astra)
        self.assertTrue(inst.is_compliant)

        # Заявка на продление не должна создавать дубликат установки
        req_renew = SoftwareRequest.objects.create(
            requester=self.employee,
            workstation=self.ws1,
            software_product=self.product,
            request_type=SoftwareRequest.RequestType.RENEWAL,
            justification="Продление подписки",
        )
        fulfill_software_request(req_renew, lic_astra, reviewer=self.employee)
        self.assertEqual(
            Installation.objects.filter(workstation=self.ws1, software_product=self.product, is_active=True).count(),
            1,
        )

        req_rej = SoftwareRequest.objects.create(
            requester=self.employee,
            workstation=self.ws2,
            software_product=self.other_product,
            justification="Лишнее ПО",
        )
        reject_software_request(req_rej, reviewer=self.employee, reason="Не согласовано")
        req_rej.refresh_from_db()
        self.assertEqual(req_rej.status, SoftwareRequest.Status.REJECTED)

    def test_inventory_agent_api_and_rebinding(self):
        client = Client()
        Workstation.objects.create(
            inventory_number="INV-FIN-REAL",
            hostname="WS-API-99",
            ip_address="10.0.0.99",
            os_name="Astra Linux 1.7",
            department=self.dept_fin,
        )
        payload = {
            "hostname": "WS-API-99",
            "ip_address": "10.0.0.99",
            "os_name": "Astra Linux 1.7",
            "installed_software": [
                {"name": "Astra Linux Special Edition", "version": "1.7"},
                {"name": "Unlicensed Tool", "version": "3.0"},
            ],
        }
        res_unauth = client.post(
            "/api/v1/inventory/report/",
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(res_unauth.status_code, 401)

        res_bad_ip = client.post(
            "/api/v1/inventory/report/",
            data=json.dumps({"hostname": "WS-BAD-IP", "ip_address": "not-an-ip"}),
            content_type="application/json",
            HTTP_X_API_TOKEN=settings.INVENTORY_API_TOKEN,
        )
        self.assertEqual(res_bad_ip.status_code, 400)

        res_ok = client.post(
            "/api/v1/inventory/report/",
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_X_API_TOKEN=settings.INVENTORY_API_TOKEN,
        )
        self.assertEqual(res_ok.status_code, 200)
        data = res_ok.json()
        self.assertEqual(data["unlicensed_detected"], 2)
        self.assertEqual(Installation.objects.filter(discovered_by_agent=True).count(), 2)

        # Проверяем, что инвентарный номер и подразделение существующей станции не затерлись
        ws = Workstation.objects.get(hostname="WS-API-99")
        self.assertEqual(ws.inventory_number, "INV-FIN-REAL")
        self.assertEqual(ws.department, self.dept_fin)

        # Появляется свободная лицензия: повторный отчет агента должен привязать ее к нелицензионной установке
        License.objects.create(
            software_product=self.product,
            license_type=self.ltype,
            license_key="ASTRA-AUTO-BIND",
            total_seats=2,
            lifecycle_stage=License.LifecycleStage.RESERVE,
        )
        res_rebind = client.post(
            "/api/v1/inventory/report/",
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_X_API_TOKEN=settings.INVENTORY_API_TOKEN,
        )
        self.assertEqual(res_rebind.status_code, 200)
        rebind_data = res_rebind.json()
        self.assertEqual(rebind_data["newly_allocated_licenses"], 1)
        self.assertEqual(rebind_data["unlicensed_detected"], 1)
        self.assertEqual(Installation.objects.filter(workstation=ws, is_active=True).count(), 2)