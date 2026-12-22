from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.billing.postpaid import issue_postpaid_bills, post_grace_reminders


class Command(BaseCommand):
    help = "Issue simulated Pro bills and post grace-period reminders."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=50)

    def handle(self, *args, **options):
        try:
            issued = issue_postpaid_bills(limit=options["limit"])
            reminders = post_grace_reminders(limit=options["limit"])
        except ValidationError as exc:
            raise CommandError(exc.messages[0]) from exc
        self.stdout.write(f"Simulated bills issued: {issued}")
        self.stdout.write(f"In-app reminders posted: {reminders}")
