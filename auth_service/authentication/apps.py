from django.apps import AppConfig
from django.conf import settings

class AuthenticationConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'authentication'

    def ready(self):
        # Apply monkeypatch for dual algorithm verification support
        from rest_framework_simplejwt import state
        from authentication.backends import DualAlgorithmTokenBackend

        state.token_backend = DualAlgorithmTokenBackend(
            algorithm=settings.SIMPLE_JWT['ALGORITHM'],
            signing_key=settings.SIMPLE_JWT['SIGNING_KEY'],
            verifying_key=settings.SIMPLE_JWT['VERIFYING_KEY'],
        )
