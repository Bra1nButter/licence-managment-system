from django.core.management.base import BaseCommand
from apps.licenses.services import refresh_expiring_licenses


class Command(BaseCommand):
    help = "Проверяет сроки действия лицензий и переводит истекающие/просроченные по этапам ЖЦ (EXPIRING/EXPIRED)."

    def handle(self, *args, **options):
        stats = refresh_expiring_licenses()
        self.stdout.write(
            self.style.SUCCESS(
                f"Контроль сроков выполнен: переведено в EXPIRING — {stats['expiring']}, "
                f"переведено в EXPIRED — {stats['expired']}."
            )
        )