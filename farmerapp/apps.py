import sys
import threading

from django.apps import AppConfig
from django.conf import settings


class FarmerappConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "farmerapp"

    def ready(self):
        import farmersproject.middleware  # noqa: F401

        mgmt_cmds = {"migrate", "makemigrations", "collectstatic", "check", "test", "shell", "createsuperuser"}
        is_mgmt = len(sys.argv) > 1 and sys.argv[1] in mgmt_cmds
        if getattr(settings, "PRELOAD_ML_MODEL", False) and not is_mgmt:
            from farmerapp.ml_service import warmup_model

            threading.Thread(target=warmup_model, daemon=True, name="ml-model-warmup").start()
