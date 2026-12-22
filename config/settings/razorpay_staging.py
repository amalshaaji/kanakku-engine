"""HTTPS settings for the isolated Razorpay Test Mode deployment."""

import os
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured

for variable in ("DATABASE_URL", "MIGRATION_DATABASE_URL"):
    database_url = os.environ.get(variable, "")
    if variable == "MIGRATION_DATABASE_URL" and not database_url:
        continue
    if urlsplit(database_url).path != "/kanakku_razorpay_test":
        raise ImproperlyConfigured(
            f"{variable} must use the dedicated kanakku_razorpay_test database."
        )

if os.environ.get("RAZORPAY_MODE") != "test" or not os.environ.get(
    "RAZORPAY_KEY_ID", ""
).startswith("rzp_test_"):
    raise ImproperlyConfigured("Razorpay staging requires Test Mode credentials.")

from .render import *  # noqa: E402, F403

DEPLOYMENT_ENVIRONMENT = "test"
RUNTIME_ALERTS_ENABLED = False
