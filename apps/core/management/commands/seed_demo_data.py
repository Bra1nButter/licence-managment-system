from datetime import date, timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from django.db import transaction
from apps.catalog.models import (
    LicenseType,
    SoftwareCategory,
    SoftwareProduct,
    Vendor,
    Workstation,
)
from apps.core.models import Department, Employee
from apps.licenses.models import Contract, Installation, License, SoftwareRequest
from apps.licenses.services import allocate_license_to_workstation, transition_license_stage


class Command(BaseCommand):
    help = "Заполняет БД демонстрационными данными и учетными записями RBAC для АИС 'SoftCycle'"

    def _ensure_rbac_groups(self):
        groups = {}
        for role_code, _ in Employee.Role.choices:
            group, _ = Group.objects.get_or_create(name=role_code)
            groups[role_code] = group
        return groups

    def _ensure_user_for_employee(
        self,
        *,
        username: str,
        password: str,
        email: str,
        employee: Employee,
        groups: dict,
        is_superuser: bool = False,
    ):
        User = get_user_model()
        user = User.objects.filter(username=username).first()
        if user is None:
            if is_superuser:
                user = User.objects.create_superuser(username=username, email=email, password=password)
            else:
                user = User.objects.create_user(username=username, email=email, password=password)
        if employee.user_id != user.id:
            employee.user = user
            employee.save(update_fields=["user"])
        target_group = groups.get(employee.role)
        if target_group:
            user.groups.add(target_group)
        return user

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        groups = self._ensure_rbac_groups()

        if not User.objects.filter(username="admin").exists():
            admin_user = User.objects.create_superuser("admin", "admin@softcycle.ru", "admin123")
            self.stdout.write(self.style.SUCCESS("Создан суперпользователь: admin / admin123"))
        else:
            admin_user = User.objects.get(username="admin")
        admin_user.groups.add(groups[Employee.Role.ADMIN])

        today = date.today()

        if License.objects.exists():
            dept_it = Department.objects.filter(code="IT-01").first()
            if dept_it and not Employee.objects.filter(personnel_number="ТАБ-000").exists():
                Employee.objects.create(
                    user=admin_user,
                    personnel_number="ТАБ-000",
                    full_name="Соколов Игорь Владимирович",
                    email="admin@softcycle.ru",
                    position="Руководитель ИТ-департамента / Администратор ИС",
                    department=dept_it,
                    role=Employee.Role.ADMIN,
                    status=Employee.Status.ACTIVE,
                    hired_at=today - timedelta(days=1500),
                )
            for personnel_no, username in (
                ("ТАБ-001", "sam_engineer"),
                ("ТАБ-002", "finance_director"),
                ("ТАБ-003", "employee_cad"),
            ):
                emp = Employee.objects.filter(personnel_number=personnel_no).first()
                if emp:
                    self._ensure_user_for_employee(
                        username=username,
                        password=os_demo_password(),
                        email=emp.email,
                        employee=emp,
                        groups=groups,
                    )
            self.stdout.write(self.style.WARNING("Демонстрационные данные уже присутствуют в БД (RBAC-привязки проверены)."))
            return

        # 1. Подразделения
        dept_it = Department.objects.create(code="IT-01", name="Департамент информационных технологий", manager_name="Соколов И.В.")
        dept_buh = Department.objects.create(code="FIN-02", name="Финансово-экономическое управление", manager_name="Морозова Е.А.")
        dept_eng = Department.objects.create(code="ENG-03", name="Проектно-конструкторский отдел", manager_name="Громов Д.С.")
        Department.objects.create(code="SEC-04", name="Отдел информационной безопасности", manager_name="Белов А.Н.")

        # 2. Сотрудники и учетные записи RBAC
        Employee.objects.create(
            user=admin_user,
            personnel_number="ТАБ-000",
            full_name="Соколов Игорь Владимирович",
            email="admin@softcycle.ru",
            position="Руководитель ИТ-департамента / Администратор ИС",
            department=dept_it,
            role=Employee.Role.ADMIN,
            status=Employee.Status.ACTIVE,
            hired_at=today - timedelta(days=1500),
        )
        emp_sam = Employee.objects.create(
            personnel_number="ТАБ-001",
            full_name="Волков Артем Игоревич",
            email="volkov@enterprise.ru",
            position="Ведущий инженер SAM",
            department=dept_it,
            role=Employee.Role.IT_ASSET_MANAGER,
            status=Employee.Status.ACTIVE,
            hired_at=today - timedelta(days=900),
        )
        emp_fin = Employee.objects.create(
            personnel_number="ТАБ-002",
            full_name="Морозова Елена Андреевна",
            email="morozova@enterprise.ru",
            position="Финансовый директор",
            department=dept_buh,
            role=Employee.Role.FINANCE_MANAGER,
            status=Employee.Status.ACTIVE,
            hired_at=today - timedelta(days=1200),
        )
        emp_cad = Employee.objects.create(
            personnel_number="ТАБ-003",
            full_name="Кузнецов Дмитрий Олегович",
            email="kuznetsov@enterprise.ru",
            position="Инженер-проектировщик",
            department=dept_eng,
            role=Employee.Role.EMPLOYEE,
            status=Employee.Status.ACTIVE,
            hired_at=today - timedelta(days=500),
        )
        emp_dismissed = Employee.objects.create(
            personnel_number="ТАБ-004",
            full_name="Орлов Сергей Викторович",
            email="orlov@enterprise.ru",
            position="Бухгалтер-расчетчик",
            department=dept_buh,
            role=Employee.Role.EMPLOYEE,
            status=Employee.Status.DISMISSED,
            hired_at=today - timedelta(days=600),
            dismissed_at=today - timedelta(days=15),
        )

        self._ensure_user_for_employee(
            username="sam_engineer",
            password=os_demo_password(),
            email=emp_sam.email,
            employee=emp_sam,
            groups=groups,
        )
        self._ensure_user_for_employee(
            username="finance_director",
            password=os_demo_password(),
            email=emp_fin.email,
            employee=emp_fin,
            groups=groups,
        )
        self._ensure_user_for_employee(
            username="employee_cad",
            password=os_demo_password(),
            email=emp_cad.email,
            employee=emp_cad,
            groups=groups,
        )

        # 3. Справочники каталога
        v_astra = Vendor.objects.create(name="Группа Астра", country="Россия", website="https://astralinux.ru")
        v_myoffice = Vendor.objects.create(name="МойОфис (Новые облачные технологии)", country="Россия", website="https://myoffice.ru")
        v_kaspersky = Vendor.objects.create(name="Лаборатория Касперского", country="Россия", website="https://kaspersky.ru")
        v_pgpro = Vendor.objects.create(name="Postgres Professional", country="Россия", website="https://postgrespro.ru")
        v_ascon = Vendor.objects.create(name="АСКОН", country="Россия", website="https://ascon.ru")
        v_ms = Vendor.objects.create(name="Microsoft Corp.", country="США", website="https://microsoft.com")

        cat_os = SoftwareCategory.objects.create(code="OS", name="Операционные системы")
        cat_office = SoftwareCategory.objects.create(code="OFFICE", name="Офисные пакеты")
        cat_sec = SoftwareCategory.objects.create(code="SEC", name="Средства защиты информации")
        cat_dbms = SoftwareCategory.objects.create(code="DBMS", name="Системы управления БД")
        cat_cad = SoftwareCategory.objects.create(code="CAD", name="САПР и инженерное ПО")

        lt_perp = LicenseType.objects.create(code="PERPETUAL", name="Бессрочная коммерческая", is_expirable=False)
        lt_sub = LicenseType.objects.create(code="SUBSCRIPTION", name="Годовая подписка", is_expirable=True)
        lt_corp = LicenseType.objects.create(code="CORP_KEY", name="Корпоративный пул (Volume)", is_expirable=True)

        # 4. Программные продукты
        p_astra = SoftwareProduct.objects.create(
            name="Astra Linux Special Edition",
            version="1.7",
            vendor=v_astra,
            category=cat_os,
            is_domestic_registry=True,
            registry_number="2615",
            criticality=SoftwareProduct.Criticality.CRITICAL,
        )
        p_myoffice = SoftwareProduct.objects.create(
            name="МойОфис Стандартный",
            version="2.6",
            vendor=v_myoffice,
            category=cat_office,
            is_domestic_registry=True,
            registry_number="2832",
            criticality=SoftwareProduct.Criticality.HIGH,
        )
        p_kes = SoftwareProduct.objects.create(
            name="Kaspersky Endpoint Security",
            version="12.1",
            vendor=v_kaspersky,
            category=cat_sec,
            is_domestic_registry=True,
            registry_number="1205",
            criticality=SoftwareProduct.Criticality.CRITICAL,
        )
        p_pgpro = SoftwareProduct.objects.create(
            name="Postgres Pro Enterprise",
            version="16",
            vendor=v_pgpro,
            category=cat_dbms,
            is_domestic_registry=True,
            registry_number="2059",
            criticality=SoftwareProduct.Criticality.CRITICAL,
        )
        p_kompas = SoftwareProduct.objects.create(
            name="КОМПАС-3D",
            version="v22",
            vendor=v_ascon,
            category=cat_cad,
            is_domestic_registry=True,
            registry_number="1583",
            criticality=SoftwareProduct.Criticality.HIGH,
        )
        p_win = SoftwareProduct.objects.create(
            name="Microsoft Windows Pro",
            version="10/11",
            vendor=v_ms,
            category=cat_os,
            is_domestic_registry=False,
            criticality=SoftwareProduct.Criticality.MEDIUM,
        )

        # 5. Рабочие станции
        ws_it = Workstation.objects.create(
            inventory_number="INV-PC-001",
            hostname="WS-IT-01",
            ip_address="192.168.10.11",
            device_type=Workstation.DeviceType.PC,
            os_name="Astra Linux SE 1.7",
            department=dept_it,
            employee=emp_sam,
            status=Workstation.Status.ACTIVE,
        )
        ws_fin = Workstation.objects.create(
            inventory_number="INV-PC-002",
            hostname="WS-FIN-01",
            ip_address="192.168.10.21",
            device_type=Workstation.DeviceType.LAPTOP,
            os_name="Astra Linux SE 1.7",
            department=dept_buh,
            employee=emp_fin,
            status=Workstation.Status.ACTIVE,
        )
        ws_eng = Workstation.objects.create(
            inventory_number="INV-PC-003",
            hostname="WS-ENG-01",
            ip_address="192.168.10.31",
            device_type=Workstation.DeviceType.PC,
            os_name="Windows 10 Pro",
            department=dept_eng,
            employee=emp_cad,
            status=Workstation.Status.ACTIVE,
        )
        ws_dismissed = Workstation.objects.create(
            inventory_number="INV-PC-004",
            hostname="WS-FIN-OLD",
            ip_address="192.168.10.29",
            device_type=Workstation.DeviceType.PC,
            os_name="Astra Linux SE 1.7",
            department=dept_buh,
            employee=emp_dismissed,
            status=Workstation.Status.ACTIVE,
        )
        ws_decomm = Workstation.objects.create(
            inventory_number="INV-SRV-009",
            hostname="SRV-OLD-DB",
            ip_address="192.168.10.99",
            device_type=Workstation.DeviceType.SERVER,
            os_name="Astra Linux SE 1.7",
            department=dept_it,
            employee=emp_sam,
            status=Workstation.Status.DECOMMISSIONED,
        )

        # 6. Договоры поставки
        c_softline = Contract.objects.create(
            contract_number="ДП-2025/104-СЛ",
            signed_date=today - timedelta(days=340),
            supplier_name="АО «СофтЛайн Трейд»",
            total_amount=Decimal("680000.00"),
            valid_until=today + timedelta(days=25),
        )
        c_mont = Contract.objects.create(
            contract_number="ДП-2026/019-МНТ",
            signed_date=today - timedelta(days=60),
            supplier_name="ООО «МОНТ»",
            total_amount=Decimal("520000.00"),
            valid_until=today + timedelta(days=305),
        )

        # 7. Лицензии на разных этапах жизненного цикла
        lic_astra = License.objects.create(
            software_product=p_astra,
            license_type=lt_perp,
            contract=c_mont,
            license_key="ASTRA-SE17-CORP-9941",
            total_seats=10,
            unit_cost=Decimal("240000.00"),
            annual_renewal_cost=Decimal("48000.00"),
            start_date=today - timedelta(days=60),
            expiration_date=None,
            lifecycle_stage=License.LifecycleStage.RESERVE,
            responsible=emp_sam,
        )
        lic_myoffice = License.objects.create(
            software_product=p_myoffice,
            license_type=lt_sub,
            contract=c_softline,
            license_key="MYOFF-STD-2025-7720",
            total_seats=10,
            unit_cost=Decimal("140000.00"),
            annual_renewal_cost=Decimal("125000.00"),
            start_date=today - timedelta(days=340),
            expiration_date=today + timedelta(days=18),
            lifecycle_stage=License.LifecycleStage.RESERVE,
            responsible=emp_sam,
        )
        lic_kes = License.objects.create(
            software_product=p_kes,
            license_type=lt_corp,
            contract=c_softline,
            license_key="KES-12-SEC-8812",
            total_seats=15,
            unit_cost=Decimal("180000.00"),
            annual_renewal_cost=Decimal("160000.00"),
            start_date=today - timedelta(days=345),
            expiration_date=today + timedelta(days=12),
            lifecycle_stage=License.LifecycleStage.RESERVE,
            responsible=emp_sam,
        )
        lic_pgpro = License.objects.create(
            software_product=p_pgpro,
            license_type=lt_sub,
            contract=c_mont,
            license_key="PGPRO-ENT16-0042",
            total_seats=2,
            unit_cost=Decimal("280000.00"),
            annual_renewal_cost=Decimal("95000.00"),
            start_date=today - timedelta(days=50),
            expiration_date=today + timedelta(days=315),
            lifecycle_stage=License.LifecycleStage.RESERVE,
            responsible=emp_sam,
        )
        lic_kompas = License.objects.create(
            software_product=p_kompas,
            license_type=lt_sub,
            contract=c_softline,
            license_key="KOMPAS-3D-V22-5519",
            total_seats=2,
            unit_cost=Decimal("120000.00"),
            annual_renewal_cost=Decimal("75000.00"),
            start_date=today - timedelta(days=120),
            expiration_date=today + timedelta(days=245),
            lifecycle_stage=License.LifecycleStage.RESERVE,
            responsible=emp_sam,
        )
        License.objects.create(
            software_product=p_win,
            license_type=lt_perp,
            contract=None,
            license_key="WIN10-LEGACY-0019",
            total_seats=5,
            unit_cost=Decimal("90000.00"),
            annual_renewal_cost=Decimal("0.00"),
            start_date=today - timedelta(days=1000),
            expiration_date=today - timedelta(days=40),
            lifecycle_stage=License.LifecycleStage.EXPIRED,
            responsible=emp_sam,
            notes="Устаревший пул, подлежит импортозамещению на Astra Linux.",
        )

        # 8. Выдача лицензий и инсталляции (включая кандидатов на рехарвестинг)
        # Для демонстрации списания ПК фиксируем историческую установку на ws_decomm до списания
        ws_decomm.status = Workstation.Status.ACTIVE
        ws_decomm.save(update_fields=["status"])

        for ws in (ws_it, ws_fin, ws_dismissed, ws_decomm):
            allocate_license_to_workstation(lic_astra, ws, actor=emp_sam)

        for ws in (ws_it, ws_fin, ws_dismissed):
            allocate_license_to_workstation(lic_myoffice, ws, actor=emp_sam)

        for ws in (ws_it, ws_fin, ws_eng):
            allocate_license_to_workstation(lic_kes, ws, actor=emp_sam)

        allocate_license_to_workstation(lic_pgpro, ws_decomm, actor=emp_sam)
        allocate_license_to_workstation(lic_kompas, ws_eng, actor=emp_sam)

        ws_decomm.status = Workstation.Status.DECOMMISSIONED
        ws_decomm.save(update_fields=["status"])

        # Перевод истекающих подписок в этап EXPIRING
        transition_license_stage(
            lic_myoffice,
            License.LifecycleStage.EXPIRING,
            actor=emp_sam,
            comment="До истечения подписки МойОфис осталось менее 30 дней.",
        )
        transition_license_stage(
            lic_kes,
            License.LifecycleStage.EXPIRING,
            actor=emp_sam,
            comment="Требуется продление сертификата Kaspersky Endpoint Security.",
        )

        # Нелицензионная установка (обнаруженная агентом)
        Installation.objects.create(
            workstation=ws_eng,
            software_product=p_win,
            license=None,
            installed_at=today - timedelta(days=10),
            is_active=True,
            discovered_by_agent=True,
        )

        # 9. Заявки на ПО
        SoftwareRequest.objects.create(
            requester=emp_cad,
            workstation=ws_eng,
            software_product=p_myoffice,
            request_type=SoftwareRequest.RequestType.NEW_INSTALL,
            justification="Необходим табличный редактор МойОфис для подготовки спецификаций.",
            status=SoftwareRequest.Status.NEW,
        )
        SoftwareRequest.objects.create(
            requester=emp_fin,
            workstation=ws_fin,
            software_product=p_myoffice,
            request_type=SoftwareRequest.RequestType.RENEWAL,
            justification="Продление корпоративной подписки МойОфис Стандартный на следующий год.",
            status=SoftwareRequest.Status.APPROVED,
            reviewed_by=emp_sam,
        )

        self.stdout.write(self.style.SUCCESS("Демонстрационные данные и RBAC-аккаунты АИС 'SoftCycle' успешно загружены!"))


def os_demo_password() -> str:
    return "softcycle123"