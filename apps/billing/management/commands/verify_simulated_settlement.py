from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.billing.postpaid import verify_simulated_settlement


class Command(BaseCommand):
    help = "Record a simulated postpaid settlement for a specific bill."

    def add_arguments(self, parser):
        parser.add_argument("bill_id", type=UUID)
        parser.add_argument("amount_paise", type=int)

    def handle(self, *args, **options):
        try:
            created = verify_simulated_settlement(
                bill_id=options["bill_id"], amount_paise=options["amount_paise"]
            )
        except ValidationError as exc:
            raise CommandError(exc.messages[0]) from exc
        self.stdout.write(
            "Simulated settlement verified." if created else "Bill already settled."
        )
