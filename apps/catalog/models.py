from django.db import models
from apps.core.models import Department, Employee


class Vendor(models.Model):
    name = models.CharField("Наименование правообладателя", max_length=150, unique=True)
    country = models.CharField("Страна юрисдикции", max_length=100, default="Россия")
    website = models.URLField("Официальный сайт", blank=True)
    support_email = models.EmailField("Email поддержки", blank=True)

    class Meta:
        verbose_name = "Вендор (Правообладатель)"
        verbose_name_plural = "Вендоры (Правообладатели)"
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.country})"


class SoftwareCategory(models.Model):
    code = models.CharField("Код категории", max_length=30, unique=True)
    name = models.CharField("Наименование категории", max_length=150)

    class Meta:
        verbose_name = "Категория ПО"
        verbose_name_plural = "Категории ПО"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class LicenseType(models.Model):
    code = models.CharField("Код типа лицензии", max_length=30, unique=True)
    name = models.CharField("Наименование типа лицензии", max_length=150)
    is_expirable = models.BooleanField("Срочная (имеет срок окончания)", default=True)

    class Meta:
        verbose_name = "Тип лицензирования"
        verbose_name_plural = "Типы лицензирования"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class SoftwareProduct(models.Model):
    class Criticality(models.TextChoices):
        LOW = "LOW", "Низкая"
        MEDIUM = "MEDIUM", "Средняя"
        HIGH = "HIGH", "Высокая"
        CRITICAL = "CRITICAL", "Критическая"

    name = models.CharField("Наименование ПО", max_length=200)
    version = models.CharField("Версия / Редакция", max_length=50)
    vendor = models.ForeignKey(
        Vendor,
        verbose_name="Правообладатель",
        on_delete=models.PROTECT,
        related_name="products",
    )
    category = models.ForeignKey(
        SoftwareCategory,
        verbose_name="Категория ПО",
        on_delete=models.PROTECT,
        related_name="products",
    )
    is_domestic_registry = models.BooleanField(
        "В Реестре отечественного ПО",
        default=False,
        help_text="Признак включения в Единый реестр российских программ Минцифры РФ",
    )
    registry_number = models.CharField("Номер в Реестре Минцифры", max_length=50, blank=True)
    criticality = models.CharField(
        "Критичность для бизнеса",
        max_length=20,
        choices=Criticality.choices,
        default=Criticality.MEDIUM,
    )

    class Meta:
        verbose_name = "Программный продукт"
        verbose_name_plural = "Программные продукты"
        ordering = ["name", "version"]
        constraints = [
            models.UniqueConstraint(
                fields=["name", "version", "vendor"],
                name="unique_product_version_vendor",
            )
        ]

    def __str__(self) -> str:
        return f"{self.name} v{self.version}"


class Workstation(models.Model):
    class DeviceType(models.TextChoices):
        PC = "PC", "Рабочая станция (ПК)"
        LAPTOP = "LAPTOP", "Ноутбук"
        SERVER = "SERVER", "Сервер"
        VM = "VM", "Виртуальная машина"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "В эксплуатации"
        REPAIR = "REPAIR", "В ремонте"
        DECOMMISSIONED = "DECOMMISSIONED", "Списан (выведен)"

    inventory_number = models.CharField("Инвентарный номер", max_length=50, unique=True)
    hostname = models.CharField("Сетевое имя (Hostname)", max_length=100, unique=True)
    ip_address = models.GenericIPAddressField("IP-адрес", null=True, blank=True)
    device_type = models.CharField(
        "Тип устройства",
        max_length=20,
        choices=DeviceType.choices,
        default=DeviceType.PC,
    )
    os_name = models.CharField("Операционная система", max_length=100)
    department = models.ForeignKey(
        Department,
        verbose_name="Подразделение",
        on_delete=models.PROTECT,
        related_name="workstations",
    )
    employee = models.ForeignKey(
        Employee,
        verbose_name="Ответственный сотрудник",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="workstations",
    )
    status = models.CharField(
        "Статус оборудования",
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    last_seen_at = models.DateTimeField("Последний отклик агента", null=True, blank=True)

    class Meta:
        verbose_name = "Рабочая станция / Сервер"
        verbose_name_plural = "Рабочие станции и серверы"
        ordering = ["hostname"]

    def __str__(self) -> str:
        return f"{self.hostname} ({self.inventory_number})"