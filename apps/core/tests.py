from django.contrib.auth import get_user_model
from django.test import TestCase
from apps.core.models import Department, Employee, LifecycleLog
from apps.core.services import get_user_employee, get_user_role, log_lifecycle_event


class CoreModelsAndAuditTests(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(
            code="IT-01",
            name="Департамент информационных технологий",
            manager_name="Соколов И.В.",
        )
        self.user = get_user_model().objects.create_user(
            username="ivanov_sam",
            email="ivanov@enterprise.ru",
            password="testpassword123",
        )
        self.emp = Employee.objects.create(
            user=self.user,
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

    def test_rbac_role_resolution_and_dismissed_block(self):
        self.assertEqual(get_user_employee(self.user), self.emp)
        self.assertEqual(get_user_role(self.user), Employee.Role.IT_ASSET_MANAGER)

        self.emp.status = Employee.Status.DISMISSED
        self.emp.save(update_fields=["status"])
        self.assertIsNone(get_user_role(self.user))

        superuser = get_user_model().objects.create_superuser("root", "root@enterprise.ru", "root123")
        self.assertEqual(get_user_role(superuser), Employee.Role.ADMIN)