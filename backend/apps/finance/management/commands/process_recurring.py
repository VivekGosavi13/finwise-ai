from django.core.management.base import BaseCommand

from apps.finance.services import generate_due_transactions


class Command(BaseCommand):
    help = "Generate all due recurring transactions (safe to run repeatedly; run daily via cron/scheduler)."

    def handle(self, *args, **options):
        n = generate_due_transactions()
        self.stdout.write(self.style.SUCCESS(f"Generated {n} transaction(s)."))
