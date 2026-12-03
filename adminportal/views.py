from datetime import date, timedelta
import csv
import json

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.models import Group, User as AuthUser
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from adminportal.models import AuditLog
from adminportal.roles import (
    ALL_ADMIN_ROLES,
    ROLE_ANALYST,
    ROLE_CONTENT_ADMIN,
    ROLE_DESCRIPTIONS,
    ROLE_SUPER_ADMIN,
    ROLE_VERIFICATION_ADMIN,
    admin_role_required,
    clear_failed_attempts,
    ensure_admin_roles,
    get_user_admin_roles,
    is_admin_portal_user,
    is_rate_limited,
    log_audit_event,
    record_failed_attempt,
    user_has_admin_role,
)
from farmerapp.ml_service import get_inference_status
from farmerapp.models import Crop, CropPrediction, Disease, FarmerProfile, Feedback


def _admin_context(request, active_nav: str, extra: dict | None = None) -> dict:
    roles = get_user_admin_roles(request.user)
    ctx = {
        "active_nav": active_nav,
        "admin_roles": roles,
        "can_verify": user_has_admin_role(request.user, [ROLE_SUPER_ADMIN, ROLE_VERIFICATION_ADMIN]),
        "can_content": user_has_admin_role(request.user, [ROLE_SUPER_ADMIN, ROLE_CONTENT_ADMIN]),
        "can_reports": user_has_admin_role(request.user, [ROLE_SUPER_ADMIN, ROLE_ANALYST, ROLE_VERIFICATION_ADMIN]),
        "is_super_admin": user_has_admin_role(request.user, [ROLE_SUPER_ADMIN]),
        "pending_badge_count": FarmerProfile.objects.filter(
            verification_status=FarmerProfile.STATUS_PENDING
        ).count(),
        "new_feedback_count": Feedback.objects.filter(status=Feedback.STATUS_NEW).count(),
    }
    if extra:
        ctx.update(extra)
    return ctx


@require_http_methods(["GET", "POST"])
def admin_login_view(request):
    """Dedicated CropSathi Admin Portal login page using Django auth."""
    if is_admin_portal_user(request.user):
        return redirect("adminportal:dashboard")

    next_url = request.GET.get("next") or request.POST.get("next") or "/admin-portal/"
    if not next_url.startswith("/admin-portal"):
        next_url = "/admin-portal/"

    if request.method == "POST":
        username = (request.POST.get("username") or "").strip()
        password = request.POST.get("password") or ""

        if is_rate_limited(request, "admin_login", username):
            messages.error(request, "Too many failed login attempts. Please wait before trying again.")
            return render(request, "adminportal/login.html", {"next": next_url})

        user = authenticate(request, username=username, password=password)
        if user is None and "@" in username:
            found = AuthUser.objects.filter(email__iexact=username).first()
            if found:
                user = authenticate(request, username=found.username, password=password)

        if user is None or not is_admin_portal_user(user):
            record_failed_attempt(request, "admin_login", username)
            messages.error(request, "Invalid administrator credentials or insufficient permissions.")
            return render(request, "adminportal/login.html", {"next": next_url, "username": username})

        clear_failed_attempts(request, "admin_login", username)
        login(request, user)
        log_audit_event(
            actor=user,
            action="admin_login",
            entity_type="AuthUser",
            entity_id=user.pk,
            summary=f"Administrator {user.username} signed into Admin Portal.",
        )
        return redirect(next_url)

    return render(request, "adminportal/login.html", {"next": next_url})


def admin_logout_view(request):
    if request.user.is_authenticated and is_admin_portal_user(request.user):
        log_audit_event(
            actor=request.user,
            action="admin_logout",
            entity_type="AuthUser",
            entity_id=request.user.pk,
            summary=f"Administrator {request.user.username} signed out.",
        )
    logout(request)
    messages.info(request, "Signed out of the Admin Portal.")
    return redirect("adminportal:login")


def _build_dashboard_summary():
    now = timezone.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = now - timedelta(days=7)
    two_weeks_ago = today_start - timedelta(days=13)

    total_farmers = FarmerProfile.objects.count()
    pending_count = FarmerProfile.objects.filter(verification_status=FarmerProfile.STATUS_PENDING).count()
    approved_count = FarmerProfile.objects.filter(verification_status=FarmerProfile.STATUS_APPROVED).count()
    rejected_count = FarmerProfile.objects.filter(verification_status=FarmerProfile.STATUS_REJECTED).count()
    suspended_count = FarmerProfile.objects.filter(verification_status=FarmerProfile.STATUS_SUSPENDED).count()

    total_predictions = CropPrediction.objects.count()
    predictions_today = CropPrediction.objects.filter(timestamp__gte=today_start).count()
    predictions_week = CropPrediction.objects.filter(timestamp__gte=week_start).count()
    feedback_awaiting = Feedback.objects.filter(
        status__in=[Feedback.STATUS_NEW, Feedback.STATUS_IN_PROGRESS]
    ).count()

    reg_by_day_qs = (
        FarmerProfile.objects.filter(submitted_at__gte=two_weeks_ago)
        .annotate(day=TruncDate("submitted_at"))
        .values("day")
        .annotate(count=Count("id"))
        .order_by("day")
    )
    reg_map = {item["day"]: item["count"] for item in reg_by_day_qs if item["day"]}
    reg_labels = []
    reg_values = []
    for offset in range(14):
        d = (two_weeks_ago + timedelta(days=offset)).date()
        reg_labels.append(d.strftime("%d %b"))
        reg_values.append(reg_map.get(d, 0))

    disease_dist_qs = (
        CropPrediction.objects.exclude(plant_type="")
        .values("plant_type")
        .annotate(count=Count("id"))
        .order_by("-count")[:6]
    )
    disease_labels = [row["plant_type"] for row in disease_dist_qs]
    disease_values = [row["count"] for row in disease_dist_qs]

    return {
        "total_farmers": total_farmers,
        "pending_count": pending_count,
        "approved_count": approved_count,
        "rejected_count": rejected_count,
        "suspended_count": suspended_count,
        "total_predictions": total_predictions,
        "predictions_today": predictions_today,
        "predictions_week": predictions_week,
        "feedback_awaiting": feedback_awaiting,
        "reg_labels_json": json.dumps(reg_labels),
        "reg_values_json": json.dumps(reg_values),
        "disease_labels_json": json.dumps(disease_labels),
        "disease_values_json": json.dumps(disease_values),
    }


@admin_role_required()
def dashboard_view(request):
    """Admin overview dashboard backed by live SQL queries."""
    summary = _build_dashboard_summary()
    recent_pending = FarmerProfile.objects.filter(
        verification_status=FarmerProfile.STATUS_PENDING
    ).select_related("user")[:8]
    recent_predictions = CropPrediction.objects.select_related("farmer_profile", "user", "crop")[:8]
    recent_logs = AuditLog.objects.all()[:10]
    inference_status = get_inference_status()

    return render(
        request,
        "adminportal/dashboard.html",
        _admin_context(
            request,
            "dashboard",
            {
                **summary,
                "recent_pending": recent_pending,
                "recent_predictions": recent_predictions,
                "recent_logs": recent_logs,
                "inference_status": inference_status,
            },
        ),
    )


def _filter_registrations(request):
    status_filter = request.GET.get("status", "pending").strip()
    search = request.GET.get("q", "").strip()
    sort = request.GET.get("sort", "newest").strip()

    qs = FarmerProfile.objects.select_related("user", "reviewed_by")
    if status_filter in (
        FarmerProfile.STATUS_PENDING,
        FarmerProfile.STATUS_APPROVED,
        FarmerProfile.STATUS_REJECTED,
        FarmerProfile.STATUS_SUSPENDED,
    ):
        qs = qs.filter(verification_status=status_filter)

    if search:
        qs = qs.filter(
            Q(full_name__icontains=search)
            | Q(phone__icontains=search)
            | Q(user__email__icontains=search)
            | Q(farmer_code__icontains=search)
            | Q(district__icontains=search)
        )

    qs = qs.order_by("submitted_at" if sort == "oldest" else "-submitted_at")
    return qs, status_filter, search, sort


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_VERIFICATION_ADMIN)
def registrations_view(request):
    """Farmer verification review queue with search, filter, sort, pagination, and actions."""
    qs, status_filter, search, sort = _filter_registrations(request)
    paginator = Paginator(qs, 12)
    page_obj = paginator.get_page(request.GET.get("page"))

    counts = {
        "pending": FarmerProfile.objects.filter(verification_status=FarmerProfile.STATUS_PENDING).count(),
        "approved": FarmerProfile.objects.filter(verification_status=FarmerProfile.STATUS_APPROVED).count(),
        "rejected": FarmerProfile.objects.filter(verification_status=FarmerProfile.STATUS_REJECTED).count(),
        "all": FarmerProfile.objects.count(),
    }

    return render(
        request,
        "adminportal/registrations.html",
        _admin_context(
            request,
            "registrations",
            {
                "applications": page_obj,
                "status_filter": status_filter,
                "search": search,
                "sort": sort,
                "counts": counts,
            },
        ),
    )


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_VERIFICATION_ADMIN)
def registration_detail_view(request, pk: int):
    applicant = get_object_or_404(
        FarmerProfile.objects.select_related("user", "reviewed_by"),
        pk=pk,
    )
    return render(
        request,
        "adminportal/registration_detail.html",
        _admin_context(request, "registrations", {"applicant": applicant}),
    )


def _approve_application(pk: int, actor) -> tuple[bool, str, FarmerProfile | None]:
    with transaction.atomic():
        applicant = FarmerProfile.objects.select_for_update().filter(pk=pk).first()
        if applicant is None:
            return False, "Farmer application not found.", None
        if applicant.verification_status != FarmerProfile.STATUS_PENDING:
            return (
                False,
                f"Application {applicant.farmer_code} was already reviewed (current status: {applicant.verification_status}).",
                applicant,
            )
        applicant.verification_status = FarmerProfile.STATUS_APPROVED
        applicant.reviewed_at = timezone.now()
        applicant.reviewed_by = actor
        applicant.rejection_reason = ""
        applicant.save(
            update_fields=[
                "verification_status",
                "reviewed_at",
                "reviewed_by",
                "rejection_reason",
            ]
        )
        log_audit_event(
            actor=actor,
            action="farmer_approved",
            entity_type="FarmerProfile",
            entity_id=applicant.pk,
            summary=f"Approved farmer registration {applicant.full_name} ({applicant.farmer_code}).",
            metadata={"farmer_code": applicant.farmer_code, "district": applicant.district},
        )
        return True, f"Approved {applicant.full_name} ({applicant.farmer_code}). Farmer login is now enabled.", applicant


def _reject_application(pk: int, actor, reason: str) -> tuple[bool, str, FarmerProfile | None]:
    clean_reason = (reason or "").strip()
    if not clean_reason:
        return False, "A rejection reason is required.", None
    with transaction.atomic():
        applicant = FarmerProfile.objects.select_for_update().filter(pk=pk).first()
        if applicant is None:
            return False, "Farmer application not found.", None
        if applicant.verification_status != FarmerProfile.STATUS_PENDING:
            return (
                False,
                f"Application {applicant.farmer_code} was already reviewed (current status: {applicant.verification_status}).",
                applicant,
            )
        applicant.verification_status = FarmerProfile.STATUS_REJECTED
        applicant.reviewed_at = timezone.now()
        applicant.reviewed_by = actor
        applicant.rejection_reason = clean_reason
        applicant.save(
            update_fields=[
                "verification_status",
                "reviewed_at",
                "reviewed_by",
                "rejection_reason",
            ]
        )
        log_audit_event(
            actor=actor,
            action="farmer_rejected",
            entity_type="FarmerProfile",
            entity_id=applicant.pk,
            summary=f"Rejected farmer registration {applicant.full_name} ({applicant.farmer_code}). Reason: {clean_reason}",
            metadata={"farmer_code": applicant.farmer_code, "reason": clean_reason},
        )
        return True, f"Rejected {applicant.full_name} ({applicant.farmer_code}).", applicant


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_VERIFICATION_ADMIN)
@require_POST
def approve_registration_view(request, pk: int):
    ok, msg, _ = _approve_application(pk, request.user)
    (messages.success if ok else messages.warning)(request, msg)
    next_url = request.POST.get("next") or "/admin-portal/registrations/"
    return redirect(next_url if next_url.startswith("/admin-portal") else "/admin-portal/registrations/")


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_VERIFICATION_ADMIN)
@require_POST
def reject_registration_view(request, pk: int):
    reason = request.POST.get("rejection_reason", "")
    ok, msg, _ = _reject_application(pk, request.user, reason)
    (messages.success if ok else messages.error)(request, msg)
    next_url = request.POST.get("next") or "/admin-portal/registrations/"
    return redirect(next_url if next_url.startswith("/admin-portal") else "/admin-portal/registrations/")


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_VERIFICATION_ADMIN, ROLE_ANALYST)
def farmers_view(request):
    """Farmer directory with search, status filter, and prediction count."""
    search = request.GET.get("q", "").strip()
    status_filter = request.GET.get("status", "all").strip()

    qs = FarmerProfile.objects.select_related("user").annotate(prediction_count=Count("predictions"))
    if status_filter in (
        FarmerProfile.STATUS_APPROVED,
        FarmerProfile.STATUS_PENDING,
        FarmerProfile.STATUS_REJECTED,
        FarmerProfile.STATUS_SUSPENDED,
    ):
        qs = qs.filter(verification_status=status_filter)

    if search:
        qs = qs.filter(
            Q(full_name__icontains=search)
            | Q(phone__icontains=search)
            | Q(user__email__icontains=search)
            | Q(farmer_code__icontains=search)
            | Q(district__icontains=search)
        )

    paginator = Paginator(qs.order_by("-submitted_at"), 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "adminportal/farmers.html",
        _admin_context(
            request,
            "farmers",
            {
                "farmers": page_obj,
                "search": search,
                "status_filter": status_filter,
            },
        ),
    )


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_VERIFICATION_ADMIN, ROLE_ANALYST)
def farmer_detail_view(request, pk: int):
    farmer = get_object_or_404(
        FarmerProfile.objects.select_related("user", "reviewed_by"),
        pk=pk,
    )
    predictions = CropPrediction.objects.filter(farmer_profile=farmer).order_by("-timestamp")[:25]
    feedback_list = Feedback.objects.filter(farmer_profile=farmer).order_by("-created_at")[:25]
    return render(
        request,
        "adminportal/farmer_detail.html",
        _admin_context(
            request,
            "farmers",
            {
                "farmer": farmer,
                "predictions": predictions,
                "feedback_list": feedback_list,
            },
        ),
    )


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_VERIFICATION_ADMIN)
@require_POST
def suspend_farmer_view(request, pk: int):
    reason = (request.POST.get("suspension_reason") or "").strip()
    if not reason:
        messages.error(request, "A suspension reason is required.")
        return redirect("adminportal:farmer_detail", pk=pk)

    with transaction.atomic():
        farmer = get_object_or_404(FarmerProfile.objects.select_for_update(), pk=pk)
        farmer.verification_status = FarmerProfile.STATUS_SUSPENDED
        farmer.suspension_reason = reason
        farmer.reviewed_at = timezone.now()
        farmer.reviewed_by = request.user
        farmer.save(update_fields=["verification_status", "suspension_reason", "reviewed_at", "reviewed_by"])
        log_audit_event(
            actor=request.user,
            action="farmer_suspended",
            entity_type="FarmerProfile",
            entity_id=farmer.pk,
            summary=f"Suspended farmer {farmer.full_name} ({farmer.farmer_code}). Reason: {reason}",
            metadata={"farmer_code": farmer.farmer_code, "reason": reason},
        )
    messages.warning(request, f"Account {farmer.farmer_code} has been suspended.")
    return redirect("adminportal:farmer_detail", pk=pk)


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_VERIFICATION_ADMIN)
@require_POST
def reactivate_farmer_view(request, pk: int):
    with transaction.atomic():
        farmer = get_object_or_404(FarmerProfile.objects.select_for_update(), pk=pk)
        farmer.verification_status = FarmerProfile.STATUS_APPROVED
        farmer.suspension_reason = ""
        farmer.reviewed_at = timezone.now()
        farmer.reviewed_by = request.user
        farmer.save(update_fields=["verification_status", "suspension_reason", "reviewed_at", "reviewed_by"])
        log_audit_event(
            actor=request.user,
            action="farmer_reactivated",
            entity_type="FarmerProfile",
            entity_id=farmer.pk,
            summary=f"Reactivated farmer {farmer.full_name} ({farmer.farmer_code}).",
            metadata={"farmer_code": farmer.farmer_code},
        )
    messages.success(request, f"Account {farmer.farmer_code} has been reactivated.")
    return redirect("adminportal:farmer_detail", pk=pk)


def _parse_iso_date(raw: str) -> str:
    """Return validated YYYY-MM-DD date string or empty string if malformed."""
    val = (raw or "").strip()
    if not val:
        return ""
    try:
        return date.fromisoformat(val).isoformat()
    except ValueError:
        return ""


def _filtered_predictions(request):
    qs = CropPrediction.objects.select_related("farmer_profile", "user", "crop").order_by("-timestamp")
    search = request.GET.get("q", "").strip()
    crop_q = request.GET.get("crop", "").strip()
    date_from = _parse_iso_date(request.GET.get("from", ""))
    date_to = _parse_iso_date(request.GET.get("to", ""))

    if search:
        qs = qs.filter(
            Q(plant_type__icontains=search)
            | Q(predicted_disease__icontains=search)
            | Q(farmer_profile__full_name__icontains=search)
            | Q(farmer_profile__farmer_code__icontains=search)
        )
    if crop_q:
        qs = qs.filter(crop_label__iexact=crop_q)
    if date_from:
        qs = qs.filter(timestamp__date__gte=date_from)
    if date_to:
        qs = qs.filter(timestamp__date__lte=date_to)
    return qs, search, crop_q, date_from, date_to


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_VERIFICATION_ADMIN, ROLE_CONTENT_ADMIN, ROLE_ANALYST)
def predictions_view(request):
    qs, search, crop_q, date_from, date_to = _filtered_predictions(request)
    paginator = Paginator(qs, 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "adminportal/predictions.html",
        _admin_context(
            request,
            "predictions",
            {
                "predictions": page_obj,
                "search": search,
                "crop_q": crop_q,
                "date_from": date_from,
                "date_to": date_to,
                "crops": Crop.objects.all().order_by("name"),
                "can_export": user_has_admin_role(request.user, [ROLE_SUPER_ADMIN, ROLE_ANALYST]),
            },
        ),
    )


def _csv_cell(value):
    """Neutralize spreadsheet formula triggers in exported CSV cells."""
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_ANALYST)
def export_predictions_csv(request):
    qs, *_ = _filtered_predictions(request)
    log_audit_event(
        actor=request.user,
        action="predictions_exported",
        entity_type="CropPrediction",
        summary="Exported crop disease prediction records CSV.",
    )
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="cropsathi_predictions.csv"'
    writer = csv.writer(response)
    writer.writerow(["ID", "Farmer", "Farmer Code", "Crop", "Predicted Disease", "Confidence", "Status", "Model Version", "Timestamp"])
    for p in qs[:5000]:
        farmer_name = p.farmer_profile.full_name if p.farmer_profile else (p.user.user_name if p.user else "Unknown")
        farmer_code = p.farmer_profile.farmer_code if p.farmer_profile else "legacy"
        writer.writerow([
            p.pk,
            _csv_cell(farmer_name),
            _csv_cell(farmer_code),
            _csv_cell(p.crop_label or p.plant_type),
            _csv_cell(p.predicted_disease or p.plant_type),
            f"{round(p.confidence * 100, 1)}%" if p.confidence is not None else "N/A",
            p.inference_status,
            _csv_cell(p.model_version or "N/A"),
            p.timestamp.isoformat(),
        ])
    return response


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_CONTENT_ADMIN)
@require_http_methods(["GET", "POST"])
def crops_view(request):
    """Crop catalog management."""
    if request.method == "POST":
        action = request.POST.get("action", "create")
        if action == "toggle":
            crop = get_object_or_404(Crop, pk=request.POST.get("crop_id"))
            crop.is_active = not crop.is_active
            crop.save(update_fields=["is_active", "updated_at"])
            log_audit_event(
                actor=request.user,
                action="crop_toggled",
                entity_type="Crop",
                entity_id=crop.pk,
                summary=f"{'Activated' if crop.is_active else 'Archived'} crop '{crop.name}'.",
            )
            messages.success(request, f"Crop '{crop.name}' updated.")
            return redirect("adminportal:crops")

        crop_id = request.POST.get("crop_id")
        name = (request.POST.get("name") or "").strip()
        scientific_name = (request.POST.get("scientific_name") or "").strip()
        category = (request.POST.get("category") or "Food Crop").strip()
        growing_season = (request.POST.get("growing_season") or "").strip()
        description = (request.POST.get("description") or "").strip()
        supported = (request.POST.get("supported_disease_classes") or "").strip()
        is_ml_supported = request.POST.get("is_ml_supported") in ("1", "true", "on", "yes")

        if not name:
            messages.error(request, "Crop name is required.")
            return redirect("adminportal:crops")

        try:
            if crop_id:
                crop = get_object_or_404(Crop, pk=crop_id)
                crop.name = name
                crop.slug = slugify(name)
                crop.scientific_name = scientific_name
                crop.category = category
                crop.growing_season = growing_season
                crop.description = description
                crop.supported_disease_classes = supported
                crop.is_ml_supported = is_ml_supported
                crop.save()
                log_audit_event(
                    actor=request.user,
                    action="crop_updated",
                    entity_type="Crop",
                    entity_id=crop.pk,
                    summary=f"Updated crop '{crop.name}'.",
                )
                messages.success(request, f"Updated crop '{crop.name}'.")
            else:
                crop = Crop.objects.create(
                    name=name,
                    slug=slugify(name),
                    scientific_name=scientific_name,
                    category=category,
                    growing_season=growing_season,
                    description=description,
                    supported_disease_classes=supported,
                    is_ml_supported=is_ml_supported,
                )
                log_audit_event(
                    actor=request.user,
                    action="crop_created",
                    entity_type="Crop",
                    entity_id=crop.pk,
                    summary=f"Created crop '{crop.name}'.",
                )
                messages.success(request, f"Created crop '{crop.name}'.")
        except IntegrityError:
            messages.error(request, f"A crop named '{name}' already exists.")
        return redirect("adminportal:crops")

    crops = Crop.objects.annotate(disease_count=Count("diseases")).order_by("name")
    edit_crop = None
    edit_id = request.GET.get("edit")
    if edit_id:
        edit_crop = Crop.objects.filter(pk=edit_id).first()

    return render(
        request,
        "adminportal/crops.html",
        _admin_context(request, "crops", {"crops": crops, "edit_crop": edit_crop}),
    )


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_CONTENT_ADMIN)
@require_http_methods(["GET", "POST"])
def diseases_view(request):
    """Disease knowledge base management with draft/published/archived review workflow."""
    if request.method == "POST":
        disease_id = request.POST.get("disease_id")
        action = request.POST.get("action", "save")

        if action == "set_status" and disease_id:
            disease = get_object_or_404(Disease, pk=disease_id)
            new_status = request.POST.get("publication_status")
            if new_status in (Disease.STATUS_DRAFT, Disease.STATUS_PUBLISHED, Disease.STATUS_ARCHIVED):
                disease.publication_status = new_status
                disease.save(update_fields=["publication_status", "updated_at"])
                log_audit_event(
                    actor=request.user,
                    action="disease_status_changed",
                    entity_type="Disease",
                    entity_id=disease.pk,
                    summary=f"Changed disease '{disease.name}' publication status to {new_status}.",
                )
                messages.success(request, f"Disease '{disease.name}' marked as {new_status}.")
            return redirect("adminportal:diseases")

        crop_id = request.POST.get("crop_id")
        name = (request.POST.get("name") or "").strip()
        code = (request.POST.get("code") or "").strip()
        symptoms = (request.POST.get("symptoms") or "").strip()
        prevention = (request.POST.get("prevention") or "").strip()
        treatment = (request.POST.get("treatment_guidance") or "").strip()
        pub_status = (request.POST.get("publication_status") or Disease.STATUS_DRAFT).strip()
        reviewer = (request.POST.get("reviewed_by_professional") or "").strip()

        if not crop_id or not name or not symptoms or not treatment:
            messages.error(request, "Crop, disease name, symptoms, and treatment guidance are required.")
            return redirect("adminportal:diseases")

        crop = get_object_or_404(Crop, pk=crop_id)
        if pub_status not in (Disease.STATUS_DRAFT, Disease.STATUS_PUBLISHED, Disease.STATUS_ARCHIVED):
            pub_status = Disease.STATUS_DRAFT

        try:
            if disease_id:
                disease = get_object_or_404(Disease, pk=disease_id)
                disease.crop = crop
                disease.name = name
                disease.code = code
                disease.symptoms = symptoms
                disease.prevention = prevention
                disease.treatment_guidance = treatment
                disease.publication_status = pub_status
                disease.reviewed_by_professional = reviewer
                disease.save()
                log_audit_event(
                    actor=request.user,
                    action="disease_updated",
                    entity_type="Disease",
                    entity_id=disease.pk,
                    summary=f"Updated disease '{disease.name}' ({pub_status}).",
                )
                messages.success(request, f"Updated disease '{disease.name}'.")
            else:
                disease = Disease.objects.create(
                    crop=crop,
                    name=name,
                    code=code,
                    symptoms=symptoms,
                    prevention=prevention,
                    treatment_guidance=treatment,
                    publication_status=pub_status,
                    reviewed_by_professional=reviewer,
                )
                log_audit_event(
                    actor=request.user,
                    action="disease_created",
                    entity_type="Disease",
                    entity_id=disease.pk,
                    summary=f"Created disease '{disease.name}' ({pub_status}).",
                )
                messages.success(request, f"Created disease '{disease.name}'.")
        except IntegrityError:
            messages.error(request, f"'{name}' already exists for {crop.name}.")
        return redirect("adminportal:diseases")

    status_filter = request.GET.get("status", "all").strip()
    qs = Disease.objects.select_related("crop").order_by("crop__name", "name")
    if status_filter in (Disease.STATUS_DRAFT, Disease.STATUS_PUBLISHED, Disease.STATUS_ARCHIVED):
        qs = qs.filter(publication_status=status_filter)

    edit_disease = None
    if request.GET.get("edit"):
        edit_disease = Disease.objects.filter(pk=request.GET.get("edit")).first()

    return render(
        request,
        "adminportal/diseases.html",
        _admin_context(
            request,
            "diseases",
            {
                "diseases": qs,
                "crops": Crop.objects.all().order_by("name"),
                "status_filter": status_filter,
                "edit_disease": edit_disease,
            },
        ),
    )


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_CONTENT_ADMIN, ROLE_VERIFICATION_ADMIN)
@require_http_methods(["GET", "POST"])
def feedback_view(request):
    """Farmer feedback & support queue with internal notes and handler tracking."""
    if request.method == "POST":
        fb = get_object_or_404(Feedback, pk=request.POST.get("feedback_id"))
        new_status = request.POST.get("status", fb.status)
        admin_notes = (request.POST.get("admin_notes") or "").strip()
        if new_status in (Feedback.STATUS_NEW, Feedback.STATUS_IN_PROGRESS, Feedback.STATUS_RESOLVED):
            fb.status = new_status
        fb.admin_notes = admin_notes
        fb.handled_by = request.user
        fb.handled_at = timezone.now()
        fb.save()
        log_audit_event(
            actor=request.user,
            action="feedback_updated",
            entity_type="Feedback",
            entity_id=fb.pk,
            summary=f"Updated feedback #{fb.pk} status to '{fb.status}'.",
        )
        messages.success(request, f"Feedback #{fb.pk} updated.")
        return redirect("adminportal:feedback")

    status_filter = request.GET.get("status", "all").strip()
    qs = Feedback.objects.select_related("farmer_profile", "handled_by").order_by("-created_at", "-feedback_id")
    if status_filter in (Feedback.STATUS_NEW, Feedback.STATUS_IN_PROGRESS, Feedback.STATUS_RESOLVED):
        qs = qs.filter(status=status_filter)

    paginator = Paginator(qs, 12)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "adminportal/feedback.html",
        _admin_context(
            request,
            "feedback",
            {"feedback_items": page_obj, "status_filter": status_filter},
        ),
    )


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_ANALYST, ROLE_VERIFICATION_ADMIN)
def reports_view(request):
    """Date-filtered reports and CSV exports."""
    date_from = _parse_iso_date(request.GET.get("from", ""))
    date_to = _parse_iso_date(request.GET.get("to", ""))

    farmers_qs = FarmerProfile.objects.all()
    preds_qs = CropPrediction.objects.all()
    fb_qs = Feedback.objects.all()

    if date_from:
        farmers_qs = farmers_qs.filter(submitted_at__date__gte=date_from)
        preds_qs = preds_qs.filter(timestamp__date__gte=date_from)
        fb_qs = fb_qs.filter(created_at__date__gte=date_from)
    if date_to:
        farmers_qs = farmers_qs.filter(submitted_at__date__lte=date_to)
        preds_qs = preds_qs.filter(timestamp__date__lte=date_to)
        fb_qs = fb_qs.filter(created_at__date__lte=date_to)

    reg_breakdown = list(farmers_qs.values("verification_status").annotate(total=Count("id")).order_by("verification_status"))
    crop_breakdown = list(preds_qs.values("crop_label").annotate(total=Count("id")).order_by("-total")[:10])
    disease_breakdown = list(preds_qs.values("plant_type").annotate(total=Count("id")).order_by("-total")[:10])
    fb_breakdown = list(fb_qs.values("status").annotate(total=Count("feedback_id")).order_by("status"))

    return render(
        request,
        "adminportal/reports.html",
        _admin_context(
            request,
            "reports",
            {
                "date_from": date_from,
                "date_to": date_to,
                "reg_breakdown": reg_breakdown,
                "crop_breakdown": crop_breakdown,
                "disease_breakdown": disease_breakdown,
                "fb_breakdown": fb_breakdown,
                "total_farmers_range": farmers_qs.count(),
                "total_preds_range": preds_qs.count(),
                "total_fb_range": fb_qs.count(),
            },
        ),
    )


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_ANALYST, ROLE_VERIFICATION_ADMIN)
def export_registrations_csv(request):
    date_from = _parse_iso_date(request.GET.get("from", ""))
    date_to = _parse_iso_date(request.GET.get("to", ""))
    qs = FarmerProfile.objects.select_related("user", "reviewed_by").order_by("-submitted_at")
    if date_from:
        qs = qs.filter(submitted_at__date__gte=date_from)
    if date_to:
        qs = qs.filter(submitted_at__date__lte=date_to)

    log_audit_event(
        actor=request.user,
        action="registrations_exported",
        entity_type="FarmerProfile",
        summary="Exported farmer registrations CSV report.",
    )
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="cropsathi_registrations.csv"'
    writer = csv.writer(response)
    writer.writerow(["Farmer Code", "Full Name", "Email", "Phone", "District", "Primary Crop", "Status", "Submitted At", "Reviewed By", "Reviewed At", "Rejection Reason"])
    for f in qs[:5000]:
        writer.writerow([
            _csv_cell(f.farmer_code),
            _csv_cell(f.full_name),
            _csv_cell(f.user.email),
            _csv_cell(f.phone),
            _csv_cell(f.district),
            _csv_cell(f.primary_crop),
            f.verification_status,
            f.submitted_at.isoformat(),
            _csv_cell(f.reviewed_by.username if f.reviewed_by else ""),
            f.reviewed_at.isoformat() if f.reviewed_at else "",
            _csv_cell(f.rejection_reason),
        ])
    return response


@admin_role_required()
def activity_view(request):
    """Audit trail log view."""
    action_filter = request.GET.get("action", "").strip()
    search = request.GET.get("q", "").strip()

    qs = AuditLog.objects.select_related("actor").order_by("-created_at")
    if action_filter:
        qs = qs.filter(action=action_filter)
    if search:
        qs = qs.filter(
            Q(summary__icontains=search)
            | Q(actor_username__icontains=search)
            | Q(entity_type__icontains=search)
        )

    distinct_actions = list(AuditLog.objects.values_list("action", flat=True).distinct().order_by("action"))
    paginator = Paginator(qs, 25)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "adminportal/activity.html",
        _admin_context(
            request,
            "activity",
            {
                "logs": page_obj,
                "action_filter": action_filter,
                "search": search,
                "distinct_actions": distinct_actions,
            },
        ),
    )


@admin_role_required()
@require_http_methods(["GET", "POST"])
def settings_view(request):
    """Admin profile & Super Admin role/account management."""
    ensure_admin_roles()
    is_super = user_has_admin_role(request.user, [ROLE_SUPER_ADMIN])

    if request.method == "POST":
        form_type = request.POST.get("form_type")
        if form_type == "password":
            cur = request.POST.get("current_password") or ""
            new_pw = request.POST.get("new_password") or ""
            confirm_pw = request.POST.get("confirm_password") or ""
            if not request.user.check_password(cur):
                messages.error(request, "Current password is incorrect.")
            elif new_pw != confirm_pw:
                messages.error(request, "New passwords do not match.")
            else:
                try:
                    validate_password(new_pw, request.user)
                    request.user.set_password(new_pw)
                    request.user.save()
                    update_session_auth_hash(request, request.user)
                    log_audit_event(
                        actor=request.user,
                        action="admin_password_changed",
                        entity_type="AuthUser",
                        entity_id=request.user.pk,
                        summary=f"Admin {request.user.username} updated their password.",
                    )
                    messages.success(request, "Password updated successfully.")
                except ValidationError as exc:
                    for err in exc.messages:
                        messages.error(request, err)
            return redirect("adminportal:settings")

        if form_type in ("create_admin", "update_role") and not is_super:
            return HttpResponseForbidden(
                render(request, "adminportal/403.html", {"required_roles": [ROLE_SUPER_ADMIN]}).content
            )

        if form_type == "create_admin" and is_super:
            username = (request.POST.get("username") or "").strip()
            email = (request.POST.get("email") or "").strip().lower()
            password = request.POST.get("password") or ""
            role_name = request.POST.get("role") or ROLE_VERIFICATION_ADMIN

            if not username or not email or not password:
                messages.error(request, "Username, email, and password are required.")
            elif role_name not in ALL_ADMIN_ROLES:
                messages.error(request, "Invalid role selected.")
            elif AuthUser.objects.filter(username__iexact=username).exists():
                messages.error(request, "Username already exists.")
            else:
                try:
                    validate_password(password)
                    with transaction.atomic():
                        new_admin = AuthUser.objects.create_user(
                            username=username,
                            email=email,
                            password=password,
                            is_staff=True,
                            is_superuser=(role_name == ROLE_SUPER_ADMIN),
                        )
                        grp = Group.objects.get(name=role_name)
                        new_admin.groups.add(grp)
                        log_audit_event(
                            actor=request.user,
                            action="admin_user_created",
                            entity_type="AuthUser",
                            entity_id=new_admin.pk,
                            summary=f"Created admin user '{username}' with role '{role_name}'.",
                        )
                    messages.success(request, f"Created admin user '{username}' ({role_name}).")
                except ValidationError as exc:
                    for err in exc.messages:
                        messages.error(request, err)
            return redirect("adminportal:settings")

        if form_type == "update_role" and is_super:
            target = get_object_or_404(AuthUser, pk=request.POST.get("user_id"))
            role_name = request.POST.get("role")
            if role_name in ALL_ADMIN_ROLES:
                was_super = target.is_superuser or target.groups.filter(name=ROLE_SUPER_ADMIN).exists()
                if was_super and role_name != ROLE_SUPER_ADMIN:
                    other_super_exists = (
                        AuthUser.objects.filter(is_active=True)
                        .filter(Q(is_superuser=True) | Q(groups__name=ROLE_SUPER_ADMIN))
                        .exclude(pk=target.pk)
                        .distinct()
                        .exists()
                    )
                    if not other_super_exists:
                        messages.error(
                            request,
                            "Cannot demote the last active Super Admin. Assign another Super Admin first.",
                        )
                        return redirect("adminportal:settings")

                groups = ensure_admin_roles()
                with transaction.atomic():
                    target.groups.remove(*groups.values())
                    target.groups.add(groups[role_name])
                    target.is_staff = True
                    target.is_superuser = role_name == ROLE_SUPER_ADMIN
                    target.save(update_fields=["is_staff", "is_superuser"])
                    log_audit_event(
                        actor=request.user,
                        action="admin_role_updated",
                        entity_type="AuthUser",
                        entity_id=target.pk,
                        summary=f"Updated admin '{target.username}' role to '{role_name}'.",
                    )
                messages.success(request, f"Updated role for {target.username}.")
            return redirect("adminportal:settings")

    staff_users = []
    if is_super:
        staff_users = AuthUser.objects.filter(Q(is_staff=True) | Q(is_superuser=True)).prefetch_related("groups").order_by("username")

    return render(
        request,
        "adminportal/settings.html",
        _admin_context(
            request,
            "settings",
            {
                "staff_users": staff_users,
                "role_choices": ALL_ADMIN_ROLES,
                "role_descriptions": ROLE_DESCRIPTIONS,
            },
        ),
    )


# ---------- Admin JSON API Endpoints (Section 8 contract) ----------

@admin_role_required()
@require_GET
def api_dashboard_summary(request):
    summary = _build_dashboard_summary()
    return JsonResponse({
        "total_farmers": summary["total_farmers"],
        "pending_registrations": summary["pending_count"],
        "approved_farmers": summary["approved_count"],
        "rejected_applications": summary["rejected_count"],
        "suspended_farmers": summary["suspended_count"],
        "total_predictions": summary["total_predictions"],
        "predictions_today": summary["predictions_today"],
        "predictions_this_week": summary["predictions_week"],
        "feedback_awaiting_review": summary["feedback_awaiting"],
    })


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_VERIFICATION_ADMIN)
@require_GET
def api_registrations_list(request):
    qs, status_filter, search, sort = _filter_registrations(request)
    items = [
        {
            "id": f.pk,
            "farmer_code": f.farmer_code,
            "full_name": f.full_name,
            "email": f.user.email,
            "phone": f.phone,
            "district": f.district,
            "primary_crop": f.primary_crop,
            "verification_status": f.verification_status,
            "submitted_at": f.submitted_at.isoformat(),
            "rejection_reason": f.rejection_reason,
        }
        for f in qs[:100]
    ]
    return JsonResponse({"status": status_filter, "count": len(items), "registrations": items})


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_VERIFICATION_ADMIN)
@require_GET
def api_registration_detail(request, pk: int):
    f = get_object_or_404(FarmerProfile.objects.select_related("user", "reviewed_by"), pk=pk)
    return JsonResponse({
        "id": f.pk,
        "farmer_code": f.farmer_code,
        "full_name": f.full_name,
        "email": f.user.email,
        "phone": f.phone,
        "village": f.village,
        "district": f.district,
        "state": f.state,
        "primary_crop": f.primary_crop,
        "preferred_language": f.preferred_language,
        "id_type": f.id_type,
        "id_last4": f.id_last4,
        "verification_status": f.verification_status,
        "submitted_at": f.submitted_at.isoformat(),
        "reviewed_at": f.reviewed_at.isoformat() if f.reviewed_at else None,
        "reviewed_by": f.reviewed_by.username if f.reviewed_by else None,
        "rejection_reason": f.rejection_reason,
    })


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_VERIFICATION_ADMIN)
@require_POST
def api_approve_registration(request, pk: int):
    ok, msg, applicant = _approve_application(pk, request.user)
    if applicant is None:
        return JsonResponse({"error": msg}, status=404)
    if not ok:
        return JsonResponse({"error": msg, "verification_status": applicant.verification_status}, status=409)
    return JsonResponse({"message": msg, "verification_status": applicant.verification_status})


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_VERIFICATION_ADMIN)
@require_POST
def api_reject_registration(request, pk: int):
    reason = request.POST.get("rejection_reason", "")
    if not reason and request.content_type == "application/json":
        try:
            reason = json.loads(request.body.decode("utf-8")).get("rejection_reason", "")
        except Exception:
            reason = ""
    ok, msg, applicant = _reject_application(pk, request.user, reason)
    if not ok and applicant is None:
        code = 400 if "reason" in msg.lower() else 404
        return JsonResponse({"error": msg}, status=code)
    if not ok:
        return JsonResponse({"error": msg, "verification_status": applicant.verification_status}, status=409)
    return JsonResponse({"message": msg, "verification_status": applicant.verification_status})


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_VERIFICATION_ADMIN, ROLE_ANALYST)
@require_GET
def api_farmers_list(request):
    qs = FarmerProfile.objects.select_related("user").annotate(prediction_count=Count("predictions")).order_by("-submitted_at")
    return JsonResponse({
        "farmers": [
            {
                "id": f.pk,
                "farmer_code": f.farmer_code,
                "full_name": f.full_name,
                "district": f.district,
                "verification_status": f.verification_status,
                "prediction_count": f.prediction_count,
            }
            for f in qs[:200]
        ]
    })


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_VERIFICATION_ADMIN, ROLE_CONTENT_ADMIN, ROLE_ANALYST)
@require_GET
def api_predictions_list(request):
    qs, *_ = _filtered_predictions(request)
    return JsonResponse({
        "predictions": [
            {
                "id": p.pk,
                "farmer": p.farmer_profile.full_name if p.farmer_profile else "Legacy",
                "crop": p.crop_label or p.plant_type,
                "predicted_disease": p.predicted_disease or p.plant_type,
                "confidence": p.confidence,
                "model_version": p.model_version,
                "timestamp": p.timestamp.isoformat(),
            }
            for p in qs[:200]
        ]
    })


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_CONTENT_ADMIN)
@require_http_methods(["GET", "POST", "PUT"])
def api_crops(request):
    if request.method == "GET":
        return JsonResponse({
            "crops": list(Crop.objects.values("id", "name", "slug", "scientific_name", "category", "growing_season", "is_active"))
        })
    try:
        data = json.loads(request.body.decode("utf-8"))
    except Exception:
        return JsonResponse({"error": "Invalid JSON."}, status=400)
    name = (data.get("name") or "").strip()
    if not name:
        return JsonResponse({"error": "Crop name is required."}, status=400)
    if request.method == "PUT" and data.get("id"):
        try:
            crop_pk = int(data["id"])
        except (TypeError, ValueError):
            return JsonResponse({"error": "Invalid crop id."}, status=400)
        crop = get_object_or_404(Crop, pk=crop_pk)
        crop.name = name
        crop.slug = slugify(name)
        crop.scientific_name = data.get("scientific_name", crop.scientific_name)
        crop.category = data.get("category", crop.category)
        crop.growing_season = data.get("growing_season", crop.growing_season)
        crop.description = data.get("description", crop.description)
        try:
            with transaction.atomic():
                crop.save()
        except IntegrityError:
            return JsonResponse({"error": f"A crop named '{name}' already exists."}, status=409)
        log_audit_event(
            actor=request.user,
            action="crop_updated",
            entity_type="Crop",
            entity_id=crop.pk,
            summary=f"Updated crop '{crop.name}' via API.",
        )
        return JsonResponse({"id": crop.pk, "name": crop.name})
    try:
        with transaction.atomic():
            crop = Crop.objects.create(
                name=name,
                slug=slugify(name),
                scientific_name=data.get("scientific_name", ""),
                category=data.get("category", "Food Crop"),
                growing_season=data.get("growing_season", ""),
                description=data.get("description", ""),
            )
    except IntegrityError:
        return JsonResponse({"error": f"A crop named '{name}' already exists."}, status=409)
    log_audit_event(
        actor=request.user,
        action="crop_created",
        entity_type="Crop",
        entity_id=crop.pk,
        summary=f"Created crop '{crop.name}' via API.",
    )
    return JsonResponse({"id": crop.pk, "name": crop.name}, status=201)


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_CONTENT_ADMIN)
@require_http_methods(["GET", "POST", "PUT"])
def api_diseases(request):
    if request.method == "GET":
        return JsonResponse({
            "diseases": list(
                Disease.objects.select_related("crop").values(
                    "id", "crop_id", "crop__name", "name", "code", "publication_status"
                )
            )
        })
    try:
        data = json.loads(request.body.decode("utf-8"))
    except Exception:
        return JsonResponse({"error": "Invalid JSON."}, status=400)
    try:
        crop_pk = int(data.get("crop_id"))
    except (TypeError, ValueError):
        return JsonResponse({"error": "Valid crop_id is required."}, status=400)
    crop = get_object_or_404(Crop, pk=crop_pk)
    pub_status = data.get("publication_status")
    valid_statuses = (Disease.STATUS_DRAFT, Disease.STATUS_PUBLISHED, Disease.STATUS_ARCHIVED)
    if request.method == "PUT" and data.get("id"):
        try:
            dis_pk = int(data["id"])
        except (TypeError, ValueError):
            return JsonResponse({"error": "Invalid disease id."}, status=400)
        d = get_object_or_404(Disease, pk=dis_pk)
        d.crop = crop
        d.name = (data.get("name") or d.name).strip()
        d.symptoms = (data.get("symptoms") or d.symptoms).strip()
        d.prevention = data.get("prevention", d.prevention)
        d.treatment_guidance = (data.get("treatment_guidance") or d.treatment_guidance).strip()
        if pub_status in valid_statuses:
            d.publication_status = pub_status
        if not d.name or not d.symptoms or not d.treatment_guidance:
            return JsonResponse({"error": "Disease name, symptoms, and treatment_guidance cannot be empty."}, status=400)
        try:
            with transaction.atomic():
                d.save()
        except IntegrityError:
            return JsonResponse({"error": f"'{d.name}' already exists for {crop.name}."}, status=409)
        log_audit_event(
            actor=request.user,
            action="disease_updated",
            entity_type="Disease",
            entity_id=d.pk,
            summary=f"Updated disease '{d.name}' via API.",
        )
        return JsonResponse({"id": d.pk, "name": d.name})
    name = (data.get("name") or "").strip()
    symptoms = (data.get("symptoms") or "").strip()
    treatment_guidance = (data.get("treatment_guidance") or "").strip()
    if not name or not symptoms or not treatment_guidance:
        return JsonResponse(
            {"error": "Disease name, symptoms, and treatment_guidance are required."},
            status=400,
        )
    try:
        with transaction.atomic():
            d = Disease.objects.create(
                crop=crop,
                name=name,
                code=(data.get("code") or "").strip(),
                symptoms=symptoms,
                prevention=data.get("prevention", ""),
                treatment_guidance=treatment_guidance,
                publication_status=pub_status if pub_status in valid_statuses else Disease.STATUS_DRAFT,
            )
    except IntegrityError:
        return JsonResponse({"error": f"'{name}' already exists for {crop.name}."}, status=409)
    log_audit_event(
        actor=request.user,
        action="disease_created",
        entity_type="Disease",
        entity_id=d.pk,
        summary=f"Created disease '{d.name}' via API.",
    )
    return JsonResponse({"id": d.pk, "name": d.name}, status=201)


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_CONTENT_ADMIN, ROLE_VERIFICATION_ADMIN)
@require_http_methods(["GET", "PATCH"])
def api_feedback(request):
    if request.method == "GET":
        return JsonResponse({
            "feedback": list(
                Feedback.objects.values(
                    "feedback_id", "user_name", "user_email", "subject", "rating", "status", "admin_notes", "created_at"
                )[:200]
            )
        })
    try:
        data = json.loads(request.body.decode("utf-8"))
    except Exception:
        return JsonResponse({"error": "Invalid JSON."}, status=400)
    fb = get_object_or_404(Feedback, pk=data.get("feedback_id"))
    if data.get("status") in (Feedback.STATUS_NEW, Feedback.STATUS_IN_PROGRESS, Feedback.STATUS_RESOLVED):
        fb.status = data["status"]
    if "admin_notes" in data:
        fb.admin_notes = data["admin_notes"]
    fb.handled_by = request.user
    fb.handled_at = timezone.now()
    fb.save()
    return JsonResponse({"feedback_id": fb.pk, "status": fb.status})


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_ANALYST, ROLE_VERIFICATION_ADMIN)
@require_GET
def api_reports(request):
    return JsonResponse(_build_dashboard_summary())
