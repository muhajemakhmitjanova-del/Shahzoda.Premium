from django.apps import AppConfig

from .i18n import L


class StudioConfig(AppConfig):
    name = "studio"
    default_auto_field = "django.db.models.BigAutoField"
    verbose_name = L("Shahzoda.Premium — управление сайтом", "Shahzoda.Premium — сайтты башкаруу")
