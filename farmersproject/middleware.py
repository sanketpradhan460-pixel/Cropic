from django.conf import settings
from django.contrib.auth import logout
from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver


@receiver(user_logged_in)
def bind_session_to_server_boot(sender, request, user, **kwargs):
    """Tag newly authenticated sessions with the current server boot ID."""
    if request is not None and hasattr(request, "session"):
        request.session["_server_boot_id"] = getattr(settings, "SERVER_BOOT_ID", "")


class AutoLogoutOnServerRestartMiddleware:
    """Automatically log out stale sessions after the Django server stops and restarts."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if getattr(settings, "AUTO_LOGOUT_ON_RESTART", True) and request.user.is_authenticated:
            current_boot_id = getattr(settings, "SERVER_BOOT_ID", "")
            session_boot_id = request.session.get("_server_boot_id")
            if session_boot_id != current_boot_id:
                logout(request)
        return self.get_response(request)
