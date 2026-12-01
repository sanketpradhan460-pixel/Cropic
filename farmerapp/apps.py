from django.apps import AppConfig


class FarmerappConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "farmerapp"

    def ready(self):
        import farmersproject.middleware  # noqa: F401
