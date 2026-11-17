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
from apps.licenses.models import Installation, License
from apps.licenses.services import (
    allocate_license_to_workstation,
    execute_reharvesting,
    refresh_expiring_licenses,
    transition_license_stage,
)


class LicenseLifecycleAndComplianceTests(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(code="IT-01", name="ИТ-отдел")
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
        transition_license_stage(lic, License.LifecycleStage.RETIRED, actor=self.employee)
        self.assertEqual(lic.lifecycle_stage, License.LifecycleStage.RETIRED)
        self.assertGreaterEqual(LifecycleLog.objects.filter(entity_type="License", entity_id=lic.pk).count(), 4)

        with self.assertRaises(ValidationError):
            transition_license_stage(lic, License.LifecycleStage.ACTIVE)

    def test_quota_enforcement_and_reharvesting(self):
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
            allocate_license_to_workstation(lic, self.ws2, actor=self.employee)

        self.employee.status = Employee.Status.DISMISSED
        self.employee.save()

        result = execute_reharvesting(actor=self.employee)
        self.assertEqual(result["reclaimed_installations"], 1)
        self.assertEqual(result["returned_to_reserve"], 1)
        lic.refresh_from_db()
        self.assertEqual(lic.lifecycle_stage, License.LifecycleStage.RESERVE)
        self.assertEqual(lic.available_seats, 1)

    def test_refresh_expiring_licenses(self):
        lic = License.objects.create(
            software_product=self.product,
            license_type=self.ltype,
            license_key="ASTRA-SOON",
            total_seats=2,
            lifecycle_stage=License.LifecycleStage.ACTIVE,
            expiration_date=date.today() + timedelta(days=12),
        )
        stats = refresh_expiring_licenses()
        self.assertEqual(stats["expiring"], 1)
        lic.refresh_from_db()
        self.assertEqual(lic.lifecycle_stage, License.LifecycleStage.EXPIRING)

    def test_inventory_agent_api(self):
        client = Client()
        payload = {
            "inventory_number": "INV-API-99",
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