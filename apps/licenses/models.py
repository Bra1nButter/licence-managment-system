from datetime import date
from typing import Optional
from django.db import models
from django.utils import timezone
from apps.catalog.models import LicenseType, SoftwareProduct, Workstation
from apps.core.models import Employee


class Contract(models.Model):
    contract_number = models.CharField("Номер договора", max_length=100, unique=True)
    signed_date = models.DateField("Дата подписания")
    supplier_name = models.CharField("Поставщик / Дистрибьютор", max_length=200)
    total_amount = models.DecimalField("Сумма договора, руб.", max_digits=12, decimal_places=2)
    valid_until = models.DateField("Действует до", null=True, blank=True)

    class Meta:
        verbose_name = "Договор поставки"
        verbose_name_plural = "Договоры поставки"
        ordering = ["-signed_date"]

    def __str__(self) -> str:
        return f"Договор № {self.contract_number} от {self.signed_date} ({self.supplier_name})"


class License(models.Model):
    class LifecycleStage(models.TextChoices):
        PLANNED = "PLANNED", "1. Планирование (Заявка)"
        PURCHASED = "PURCHASED", "2. Закуплено (Поставка)"
        RESERVE = "RESERVE", "3. В резерве (Склад)"
        ACTIVE = "ACTIVE", "4. В эксплуатации"
        EXPIRING = "EXPIRING", "5. Требует продления (<30 дн.)"
        EXPIRED = "EXPIRED", "6. Истек срок действия"
        RETIRED = "RETIRED", "7. Выведено из эксплуатации (Списано)"

    software_product = models.ForeignKey(
        SoftwareProduct,
        verbose_name="Программный продукт",
        on_delete=models.PROTECT,
        related_name="licenses",
    )
    license_type = models.ForeignKey(
        LicenseType,
        verbose_name="Тип лицензии",
        on_delete=models.PROTECT,
        related_name="licenses",
    )
    contract = models.ForeignKey(
        Contract,
        verbose_name="Договор поставки",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="licenses",
    )
    license_key = models.CharField("Лицензионный ключ / Сертификат", max_length=255, db_index=True)
    total_seats = models.PositiveIntegerField("Общая квота (мест/ядер)", default=1)
    unit_cost = models.DecimalField("Стоимость закупки пакета, руб.", max_digits=12, decimal_places=2, default=0)
    annual_renewal_cost = models.DecimalField(
        "Стоимость годового продления, руб.",
        max_digits=12,
        decimal_places=2,
        default=0,
    )
    start_date = models.DateField("Дата начала действия", default=timezone.now)
    expiration_date = models.DateField("Дата окончания действия", null=True, blank=True, db_index=True)
    lifecycle_stage = models.CharField(
        "Этап жизненного цикла",
        max_length=20,
        choices=LifecycleStage.choices,
        default=LifecycleStage.PLANNED,
        db_index=True,
    )
    responsible = models.ForeignKey(
        Employee,
        verbose_name="Ответственный специалист",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="managed_licenses",
    )
    notes = models.TextField("Примечания", blank=True)

    class Meta:
        verbose_name = "Лицензия ПО"
        verbose_name_plural = "Лицензии ПО"
        ordering = ["expiration_date", "software_product__name"]

    def __str__(self) -> str:
        return f"{self.software_product} [{self.license_key}]"

    @property
    def days_until_expiration(self) -> Optional[int]:
        if not self.expiration_date:
            return None
        return (self.expiration_date - date.today()).days

    @property
    def used_seats(self) -> int:
        if hasattr(self, "active_seats_count"):
            return int(self.active_seats_count or 0)
        return self.installations.filter(is_active=True).count()

    @property
    def available_seats(self) -> int:
        return max(0, self.total_seats - self.used_seats)

    @property
    def is_overallocated(self) -> bool:
        return self.used_seats > self.total_seats

    @property
    def utilization_percent(self) -> int:
        if not self.total_seats:
            return 0
        return min(100, int(round((self.used_seats / self.total_seats) * 100)))


class Installation(models.Model):
    workstation = models.ForeignKey(
        Workstation,
        verbose_name="Рабочая станция",
        on_delete=models.CASCADE,
        related_name="installations",
    )
    software_product = models.ForeignKey(
        SoftwareProduct,
        verbose_name="Установленное ПО",
        on_delete=models.PROTECT,
        related_name="installations",
    )
    license = models.ForeignKey(
        License,
        verbose_name="Закрепленная лицензия",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="installations",
    )
    installed_at = models.DateField("Дата установки", default=timezone.now)
    uninstalled_at = models.DateField("Дата деинсталляции", null=True, blank=True)
    is_active = models.BooleanField("Активна", default=True)
    discovered_by_agent = models.BooleanField("Обнаружена агентом инвентаризации", default=False)

    class Meta:
        verbose_name = "Инсталляция ПО"
        verbose_name_plural = "Инсталляции ПО"
        ordering = ["-installed_at", "-id"]

    def __str__(self) -> str:
        return f"{self.software_product} на {self.workstation.hostname}"

    @property
    def is_compliant(self) -> bool:
        if not self.is_active:
            return True
        if not self.license_id:
            return False
        if self.license.lifecycle_stage not in (
            License.LifecycleStage.ACTIVE,
            License.LifecycleStage.EXPIRING,
        ):
            return False
        if self.license.expiration_date and self.license.expiration_date < date.today():
            return False
        if self.license.is_overallocated:
            return False
        return True


class SoftwareRequest(models.Model):
    class RequestType(models.TextChoices):
        NEW_INSTALL = "NEW_INSTALL", "Установка нового ПО"
        RENEWAL = "RENEWAL", "Продление лицензии"

    class Status(models.TextChoices):
        NEW = "NEW", "Новая"
        APPROVED = "APPROVED", "Согласована"
        FULFILLED = "FULFILLED", "Выполнена (Лицензия выдана)"
        REJECTED = "REJECTED", "Отклонена"

    requester = models.ForeignKey(
        Employee,
        verbose_name="Заявитель",
        on_delete=models.CASCADE,
        related_name="software_requests",
    )
    workstation = models.ForeignKey(
        Workstation,
        verbose_name="Рабочая станция",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="software_requests",
    )
    software_product = models.ForeignKey(
        SoftwareProduct,
        verbose_name="Программный продукт",
        on_delete=models.PROTECT,
        related_name="software_requests",
    )
    request_type = models.CharField(
        "Тип заявки",
        max_length=20,
        choices=RequestType.choices,
        default=RequestType.NEW_INSTALL,
    )
    justification = models.TextField("Производственное обоснование")
    status = models.CharField(
        "Статус заявки",
        max_length=20,
        choices=Status.choices,
        default=Status.NEW,
    )
    allocated_license = models.ForeignKey(
        License,
        verbose_name="Выделенная лицензия",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="fulfilled_requests",
    )
    reviewed_by = models.ForeignKey(
        Employee,
        verbose_name="Рассмотрел",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_requests",
    )
    created_at = models.DateTimeField("Дата подачи", auto_now_add=True)

    class Meta:
        verbose_name = "Заявка на ПО"
        verbose_name_plural = "Заявки на ПО"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Заявка #{self.pk} — {self.software_product} ({self.requester.full_name})"