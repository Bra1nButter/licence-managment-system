from django.test import TestCase
from apps.core.models import Department, Employee, LifecycleLog
from apps.core.services import log_lifecycle_event


class CoreModelsAndAuditTests(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(
            code="IT-01",
            name="Департамент информационных технологий",
            manager_name="Соколов И.В.",
        )
        self.emp = Employee.objects.create(
            personnel_number="EMP-001",
            full_name="Иванов Петр Сергеевич",
            email="ivanov@enterprise.ru",
            position="Ведущий инженер SAM",
            department=self.dept,
            role=Employee.Role.IT_ASSET_MANAGER,
            status=Employee.Status.ACTIVE,
        )

    def test_department_and_employee_str(self):
        self.assertIn("IT-01", str(self.dept))
        self.assertIn("EMP-001", str(self.emp))

    def test_log_lifecycle_event_creates_immutable_record(self):
        log = log_lifecycle_event(
            entity_type="License",
            entity_id=42,
            entity_repr="МойОфис Стандартный (KEY-001)",
            previous_state="RESERVE",
            new_state="ACTIVE",
            actor=self.emp,
            comment="Выдано по заявке #10",
        )
        self.assertEqual(LifecycleLog.objects.count(), 1)
        self.assertEqual(log.previous_state, "RESERVE")
        self.assertEqual(log.new_state, "ACTIVE")
        self.assertEqual(log.actor, self.emp)