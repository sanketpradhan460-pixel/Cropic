from functools import wraps
import logging
from typing import Iterable

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.http import HttpRequest, HttpResponseForbidden, JsonResponse
from django.shortcuts import redirect, render

logger = logging.getLogger(__name__)

ROLE_SUPER_ADMIN = "Super Admin"
ROLE_VERIFICATION_ADMIN = "Verification Admin"
ROLE_CONTENT_ADMIN = "Content Admin"
ROLE_ANALYST = "Analyst"

ALL_ADMIN_ROLES = (
    ROLE_SUPER_ADMIN,
    ROLE_VERIFICATION_ADMIN,
    ROLE_CONTENT_ADMIN,
    ROLE_ANALYST,
)

ROLE_DESCRIPTIONS = {
    ROLE_SUPER_ADMIN: "Full access across all portal sections, admin users, roles, and settings.",
    ROLE_VERIFICATION_ADMIN: "Review, approve, reject, suspend, and reactivate farmer accounts.",
    ROLE_CONTENT_ADMIN: "Manage crops, disease knowledge base, and farmer feedback.",
    ROLE_ANALYST: "View analytics dashboards, prediction records, and export reports.",
}


def ensure_admin_roles() -> dict[str, Group]:
    """Ensure the four standard CropSathi admin role groups exist."""
    groups: dict[str, Group] = {}
    for role_name in ALL_ADMIN_ROLES:
        group, _ = Group.objects.get_or_create(name=role_name)
        groups[role_name] = group
    return groups


def get_user_admin_roles(user) -> list[str]:
    """Return the list of CropSathi admin roles assigned to a user."""
    if not user or not user.is_authenticated:
        return []
    if user.is_superuser:
        return [ROLE_SUPER_ADMIN]
    names = list(
        user.groups.filter(name__in=ALL_ADMIN_ROLES).values_list("name", flat=True)
    )
    return names


def is_admin_portal_user(user) -> bool:
    """Return True if user is authenticated staff with at least one admin role or superuser."""
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return user.is_staff and user.groups.filter(name__in=ALL_ADMIN_ROLES).exists()


def user_has_admin_role(user, allowed_roles: Iterable[str] | None = None) -> bool:
    """Check whether user holds any of the allowed roles (Super Admin always passes)."""
    if not is_admin_portal_user(user):
        return False
    if user.is_superuser or user.groups.filter(name=ROLE_SUPER_ADMIN).exists():
        return True
    if not allowed_roles:
        return True
    return user.groups.filter(name__in=list(allowed_roles)).exists()


def log_audit_event(
    *,
    actor=None,
    action: str,
    entity_type: str,
    entity_id: str | int = "",
    summary: str,
    metadata: dict | None = None,
) -> None:
    """Record an administrative or security event without sensitive secrets."""
    from adminportal.models import AuditLog

    actor_username = ""
    if actor is not None and getattr(actor, "is_authenticated", False):
        actor_username = actor.username
    elif isinstance(actor, str):
        actor_username = actor
        actor = None

    AuditLog.objects.create(
        actor=actor if getattr(actor, "pk", None) else None,
        actor_username=actor_username or "system",
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id != "" else "",
        summary=summary,
        metadata=metadata or {},
    )


def admin_role_required(*allowed_roles: str):
    """Enforce admin authentication and role membership on views and API endpoints."""

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request: HttpRequest, *args, **kwargs):
            is_api = request.path.startswith("/api/") or request.headers.get("Accept") == "application/json"
            if not request.user.is_authenticated:
                if is_api:
                    return JsonResponse({"error": "Authentication required."}, status=401)
                return redirect(f"/admin-portal/login/?next={request.path}")
            if not is_admin_portal_user(request.user):
                if is_api:
                    return JsonResponse({"error": "Admin portal access required."}, status=403)
                return HttpResponseForbidden(
                    render(request, "adminportal/403.html", {"required_roles": allowed_roles}).content
                )
            if allowed_roles and not user_has_admin_role(request.user, allowed_roles):
                if is_api:
                    return JsonResponse({"error": "Insufficient admin role permissions."}, status=403)
                return HttpResponseForbidden(
                    render(request, "adminportal/403.html", {"required_roles": allowed_roles}).content
                )
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator


def approved_farmer_required(view_func):
    """Require an authenticated farmer whose verification_status is approved."""

    @wraps(view_func)
    def _wrapped(request: HttpRequest, *args, **kwargs):
        is_api = request.path.startswith("/api/") or request.headers.get("Accept") == "application/json"
        if not request.user.is_authenticated:
            if is_api:
                return JsonResponse({"error": "Please sign in as an approved farmer."}, status=401)
            messages.info(request, "Please sign in to continue.")
            return redirect(f"/login/?next={request.path}")

        profile = getattr(request.user, "farmer_profile", None)
        if profile is None:
            if is_api:
                return JsonResponse({"error": "Farmer profile required."}, status=403)
            messages.error(request, "Farmer profile not found for this account.")
            return redirect("farmerlogin")

        if profile.verification_status != "approved":
            status_msg = {
                "pending": "Your farmer registration is still pending administrator approval.",
                "rejected": "Your farmer registration was not approved. Please check the review status.",
                "suspended": "Your farmer account has been suspended by an administrator.",
            }.get(profile.verification_status, "Your account is not approved for access.")
            if is_api:
                return JsonResponse(
                    {"error": status_msg, "verification_status": profile.verification_status},
                    status=403,
                )
            messages.warning(request, status_msg)
            return redirect("farmerlogin")

        return view_func(request, *args, **kwargs)

    return _wrapped


def _client_ip(request: HttpRequest) -> str:
    """Resolve client IP without trusting X-Forwarded-For unless configured for a trusted proxy."""
    remote_addr = (request.META.get("REMOTE_ADDR") or "").strip() or "unknown"
    if not getattr(settings, "USE_X_FORWARDED_FOR", False):
        return remote_addr
    trusted_proxies = getattr(settings, "TRUSTED_PROXY_IPS", [])
    if trusted_proxies and remote_addr not in trusted_proxies:
        return remote_addr
    xff = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if xff:
        candidate = xff.split(",")[0].strip()
        if candidate:
            return candidate
    return remote_addr


def _rate_limit_key(scope: str, request: HttpRequest, identifier: str = "") -> str:
    return f"rl:{scope}:{_client_ip(request)}:{identifier.strip().lower()[:64]}"


def _increment_counter(key: str, window: int) -> int:
    """Atomically increment a cache counter where supported by the cache backend."""
    cache.add(key, 0, timeout=window)
    try:
        return int(cache.incr(key))
    except Exception:
        count = int(cache.get(key) or 0) + 1
        cache.set(key, count, timeout=window)
        return count


def _rate_limit_keys(request: HttpRequest, scope: str, identifier: str = "") -> list[str]:
    clean_id = (identifier or "").strip().lower()
    keys = [f"rl:{scope}:{_client_ip(request)}:{clean_id}"]
    if clean_id:
        keys.append(f"rl_acct:{scope}:{clean_id}")
    return keys


def is_rate_limited(request: HttpRequest, scope: str, identifier: str = "", limit: int = 8, window: int = 300) -> bool:
    """Check whether attempts for scope+IP+identifier or account exceeded limit."""
    keys = _rate_limit_keys(request, scope, identifier)
    if int(cache.get(keys[0]) or 0) >= limit:
        return True
    if len(keys) > 1 and int(cache.get(keys[1]) or 0) >= limit + 4:
        return True
    return False


def record_failed_attempt(request: HttpRequest, scope: str, identifier: str = "", window: int = 300) -> int:
    keys = _rate_limit_keys(request, scope, identifier)
    primary_count = _increment_counter(keys[0], window)
    if len(keys) > 1:
        _increment_counter(keys[1], window)
    if primary_count >= 8:
        logger.warning("Rate limit threshold reached for scope=%s ip=%s", scope, _client_ip(request))
    return primary_count


def clear_failed_attempts(request: HttpRequest, scope: str, identifier: str = "") -> None:
    for key in _rate_limit_keys(request, scope, identifier):
        cache.delete(key)


def consume_rate_limit(
    request: HttpRequest,
    scope: str,
    identifier: str = "",
    limit: int = 20,
    window: int = 300,
) -> bool:
    """Increment request count and return True when the caller is over the allowed limit."""
    key = _rate_limit_key(scope, request, identifier)
    count = _increment_counter(key, window)
    if count > limit:
        logger.warning("Rate limit exceeded for scope=%s ip=%s", scope, _client_ip(request))
        return True
    return False
