from django.conf import settings
from django.db import models


class Department(models.Model):
    code = models.CharField("Код подразделения", max_length=20, unique=True)
    name = models.CharField("Наименование подразделения", max_length=150)
    manager_name = models.CharField("ФИО руководителя", max_length=150, blank=True)

    class Meta:
        verbose_name = "Подразделение"
        verbose_name_plural = "Подразделения"
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} — {self.name}"


class Employee(models.Model):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Администратор ИС"
        IT_ASSET_MANAGER = "IT_ASSET_MANAGER", "Инженер по учету ПО"
        FINANCE_MANAGER = "FINANCE_MANAGER", "Руководитель / Финансовый аналитик"
        EMPLOYEE = "EMPLOYEE", "Сотрудник"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Работает"
        DISMISSED = "DISMISSED", "Уволен"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        verbose_name="Учетная запись",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employee_profile",
    )
    personnel_number = models.CharField("Табельный номер", max_length=30, unique=True)
    full_name = models.CharField("ФИО сотрудника", max_length=200)
    email = models.EmailField("Корпоративный Email")
    position = models.CharField("Должность", max_length=150)
    department = models.ForeignKey(
        Department,
        verbose_name="Подразделение",
        on_delete=models.PROTECT,
        related_name="employees",
    )
    role = models.CharField(
        "Роль в системе",
        max_length=30,
        choices=Role.choices,
        default=Role.EMPLOYEE,
    )
    status = models.CharField(
        "Статус сотрудника",
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    hired_at = models.DateField("Дата приема", null=True, blank=True)
    dismissed_at = models.DateField("Дата увольнения", null=True, blank=True)

    class Meta:
        verbose_name = "Сотрудник"
        verbose_name_plural = "Сотрудники"
        ordering = ["full_name"]

    def __str__(self) -> str:
        return f"{self.full_name} ({self.personnel_number})"


class LifecycleLog(models.Model):
    entity_type = models.CharField("Тип сущности", max_length=50)
    entity_id = models.PositiveBigIntegerField("ID сущности", db_index=True)
    entity_repr = models.CharField("Объект учета", max_length=255)
    previous_state = models.CharField("Предыдущий этап/статус", max_length=50, blank=True)
    new_state = models.CharField("Новый этап/статус", max_length=50)
    actor = models.ForeignKey(
        Employee,
        verbose_name="Исполнитель",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    comment = models.TextField("Комментарий / Причина", blank=True)
    created_at = models.DateTimeField("Дата и время события", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "Запись журнала ЖЦ"
        verbose_name_plural = "Журнал событий жизненного цикла"
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return f"[{self.created_at:%Y-%m-%d %H:%M}] {self.entity_repr}: {self.previous_state} -> {self.new_state}"