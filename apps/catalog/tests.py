from django.db import IntegrityError
from django.test import TestCase
from apps.catalog.models import (
    LicenseType,
    SoftwareCategory,
    SoftwareProduct,
    Vendor,
    Workstation,
)
from apps.core.models import Department


class CatalogModelsTests(TestCase):
    def setUp(self):
        self.vendor = Vendor.objects.create(name="МойОфис", country="Россия")
        self.category = SoftwareCategory.objects.create(code="OFFICE", name="Офисные пакеты")
        self.lic_type = LicenseType.objects.create(code="SUB", name="Годовая подписка", is_expirable=True)
        self.dept = Department.objects.create(code="BUH-01", name="Бухгалтерия")

    def test_software_product_unique_constraint(self):
        SoftwareProduct.objects.create(
            name="МойОфис Стандартный",
            version="2.6",
            vendor=self.vendor,
            category=self.category,
            is_domestic_registry=True,
            registry_number="2832",
        )
        with self.assertRaises(IntegrityError):
            SoftwareProduct.objects.create(
                name="МойОфис Стандартный",
                version="2.6",
                vendor=self.vendor,
                category=self.category,
            )

    def test_workstation_creation(self):
        ws = Workstation.objects.create(
            inventory_number="INV-1001",
            hostname="WS-BUH-01",
            ip_address="192.168.1.10",
            device_type=Workstation.DeviceType.PC,
            os_name="Astra Linux SE 1.7",
            department=self.dept,
        )
        self.assertEqual(ws.status, Workstation.Status.ACTIVE)
        self.assertIn("WS-BUH-01", str(ws))