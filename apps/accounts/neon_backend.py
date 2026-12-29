from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


class NeonBackend(ModelBackend):
    """Load only identities already verified by the Neon session exchange."""

    def authenticate(self, request, **credentials):
        return None

    def get_user(self, user_id):
        return (
            get_user_model()
            .objects.filter(pk=user_id, is_active=True, neon_subject__isnull=False)
            .first()
        )
