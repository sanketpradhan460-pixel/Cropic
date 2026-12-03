from decimal import Decimal, InvalidOperation
import mimetypes
import os
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User as AuthUser
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import connection, transaction
from django.db.models import Avg, Count, Q
from django.http import FileResponse, Http404, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils._os import safe_join
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.text import slugify
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from adminportal.roles import (
    approved_farmer_required,
    clear_failed_attempts,
    is_admin_portal_user,
    is_rate_limited,
    log_audit_event,
    record_failed_attempt,
)
from farmerapp.ai_service import ask_crop_mentor
from farmerapp.ml_service import (
    get_inference_status,
    inspect_image_quality,
    predict_crop_disease,
)
from farmerapp.models import (
    CommunityMessage,
    Conversation,
    Crop,
    CropPrediction,
    Disease,
    FarmerProfile,
    Feedback,
    MarketListing,
)

SCHEMES_DATA = [
    {
        "name": "PM-KISAN",
        "url": "https://pmkisan.gov.in",
        "desc": "₹6,000 a year in 3 instalments of ₹2,000 directly to eligible farmer bank accounts.",
    },
    {
        "name": "PMFBY",
        "url": "https://pmfby.gov.in",
        "desc": "Covers crop loss from pests, disease, and weather. Report loss within 72 hours on 14447.",
    },
    {
        "name": "Kisan Credit Card",
        "url": "https://pmkisan.gov.in",
        "desc": "Low-interest short-term crop credit through your bank or PACS.",
    },
    {
        "name": "Soil Health Card",
        "url": "https://soilhealth.dac.gov.in",
        "desc": "Free soil testing to understand exact nutrient needs before applying fertilisers.",
    },
    {
        "name": "Natural Farming Mission",
        "url": "https://agriwelfare.gov.in",
        "desc": "Support for natural farming clusters and bio-input adoption. Ask your block agriculture office.",
    },
    {
        "name": "e-NAM",
        "url": "https://enam.gov.in",
        "desc": "Sell produce transparently online to linked agricultural mandis across India.",
    },
    {
        "name": "Farmers Portal",
        "url": "https://farmer.gov.in",
        "desc": "Official portal for schemes and advisories. Kisan Call Centre: 1800-180-1551 (toll-free).",
    },
]


def _get_approved_profile(request):
    if not request.user.is_authenticated:
        return None
    profile = getattr(request.user, "farmer_profile", None)
    if profile and profile.verification_status == FarmerProfile.STATUS_APPROVED:
        return profile
    return None


def _validate_photo_upload(uploaded_file) -> tuple[bool, str]:
    ok, err, _ = inspect_image_quality(uploaded_file)
    return ok, err


def _find_disease_guidance(predicted_label: str, crop_obj: Crop | None = None) -> Disease | None:
    """Look up a published disease entry matching the predicted label."""
    if not predicted_label:
        return None
    qs = Disease.objects.select_related("crop").filter(
        publication_status=Disease.STATUS_PUBLISHED,
        crop__is_active=True,
    )
    if crop_obj:
        qs_crop = qs.filter(crop=crop_obj)
    else:
        qs_crop = qs

    lowered = predicted_label.lower()
    for candidate_qs in (qs_crop, qs):
        for disease in candidate_qs:
            dname = disease.name.lower()
            if dname in lowered or (disease.code and disease.code.lower() in lowered):
                return disease
        for disease in candidate_qs:
            tokens = [tok for tok in disease.name.lower().split() if len(tok) > 2]
            if tokens and all(tok in lowered for tok in tokens):
                return disease
    return None


def _get_ai_history(request, farmer: FarmerProfile | None, limit: int = 30) -> list[dict]:
    """Return chronological AI Mentor turns from DB (approved farmer) or session (guest)."""
    if farmer:
        rows = list(
            Conversation.objects.filter(farmer_profile=farmer)
            .order_by("-created_at")[:limit]
        )[::-1]
        return [
            {
                "user_message": row.user_message,
                "bot_response": row.bot_response,
                "source": row.source,
                "language": row.language,
                "created_at": timezone.localtime(row.created_at).strftime("%H:%M"),
            }
            for row in rows
        ]
    session_hist = request.session.get("ai_mentor_history") or []
    return list(session_hist[-limit:])


def _record_ai_turn(
    request,
    farmer: FarmerProfile | None,
    language: str,
    user_message: str,
    result: dict[str, str],
) -> str:
    """Persist an AI Mentor turn to DB or session and return HH:MM timestamp."""
    if farmer:
        created = Conversation.objects.create(
            farmer_profile=farmer,
            language=language,
            source=result["source"],
            user_message=user_message,
            bot_response=result["reply"],
        )
        return timezone.localtime(created.created_at).strftime("%H:%M")

    now_str = timezone.localtime(timezone.now()).strftime("%H:%M")
    session_hist = list(request.session.get("ai_mentor_history") or [])
    session_hist.append(
        {
            "user_message": user_message,
            "bot_response": result["reply"],
            "source": result["source"],
            "language": language,
            "created_at": now_str,
        }
    )
    request.session["ai_mentor_history"] = session_hist[-30:]
    request.session.modified = True
    return now_str


@ensure_csrf_cookie
def index(request):
    """Public CropSathi AI homepage faithfully matching the reference experience."""
    profile = getattr(request.user, "farmer_profile", None) if request.user.is_authenticated else None
    approved_profile = _get_approved_profile(request)
    crops = Crop.objects.filter(is_active=True).order_by("name")
    published_diseases = (
        Disease.objects.select_related("crop")
        .filter(publication_status=Disease.STATUS_PUBLISHED, crop__is_active=True)
        .order_by("crop__name", "name")
    )
    recent_listings = MarketListing.objects.select_related("farmer").filter(is_active=True)[:24]
    inference_status = get_inference_status()
    ai_history = _get_ai_history(request, approved_profile, limit=25)

    return render(
        request,
        "farmer/cropsathi_home.html",
        {
            "farmer_profile": profile,
            "approved_profile": approved_profile,
            "crops": crops,
            "published_diseases": published_diseases,
            "market_listings": recent_listings,
            "schemes": SCHEMES_DATA,
            "inference_status": inference_status,
            "ai_history": ai_history,
        },
    )


def about(request):
    return redirect("/resources/#about")


def contact(request):
    return redirect("/resources/#support")


def resources(request):
    """Agricultural resources, Agmarknet/e-NAM portals, schemes, and published disease KB."""
    published_diseases = (
        Disease.objects.select_related("crop")
        .filter(publication_status=Disease.STATUS_PUBLISHED, crop__is_active=True)
        .order_by("crop__name", "name")
    )
    crop_filter = request.GET.get("crop", "").strip()
    if crop_filter:
        published_diseases = published_diseases.filter(crop__slug=crop_filter)

    return render(
        request,
        "farmer/resources.html",
        {
            "schemes": SCHEMES_DATA,
            "published_diseases": published_diseases,
            "crops": Crop.objects.filter(is_active=True).order_by("name"),
            "selected_crop": crop_filter,
        },
    )


def _create_farmer_account(data, uploaded_photo=None) -> tuple[FarmerProfile | None, list[str]]:
    errors: list[str] = []
    full_name = (data.get("full_name") or data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    phone = "".join(ch for ch in (data.get("phone") or data.get("mobile") or "") if ch.isdigit())
    district = (data.get("district") or data.get("address") or "").strip()
    village = (data.get("village") or "").strip()
    state = (data.get("state") or "").strip()
    primary_crop = (data.get("primary_crop") or "rice").strip()
    preferred_language = (data.get("preferred_language") or "en").strip()
    id_type = (data.get("id_type") or "Aadhaar").strip()
    id_last4 = "".join(ch for ch in (data.get("id_last4") or "") if ch.isdigit())
    password = data.get("password") or ""
    confirm_password = data.get("confirm_password") or password

    if not full_name:
        errors.append("Full name is required.")
    if not email or "@" not in email:
        errors.append("A valid email address is required.")
    if len(phone) != 10:
        errors.append("Please enter a valid 10-digit mobile number.")
    if not district:
        errors.append("District is required.")
    if id_last4 and len(id_last4) != 4:
        errors.append("ID last 4 digits must be exactly 4 numbers.")
    if preferred_language not in dict(FarmerProfile.LANGUAGE_CHOICES):
        preferred_language = "en"
    if id_type not in dict(FarmerProfile.ID_TYPE_CHOICES):
        id_type = "Aadhaar"

    if not password:
        errors.append("Password is required.")
    elif password != confirm_password:
        errors.append("Passwords do not match.")
    else:
        try:
            validate_password(password)
        except ValidationError as exc:
            errors.extend(exc.messages)

    if email and AuthUser.objects.filter(Q(username__iexact=email) | Q(email__iexact=email)).exists():
        errors.append("An account with this email already exists.")

    if uploaded_photo is not None:
        ok, img_err = _validate_photo_upload(uploaded_photo)
        if not ok:
            errors.append(img_err)

    if errors:
        return None, errors

    with transaction.atomic():
        auth_user = AuthUser.objects.create_user(
            username=email,
            email=email,
            password=password,
            first_name=full_name.split()[0][:30],
            last_name=" ".join(full_name.split()[1:])[:150],
            is_active=True,
            is_staff=False,
        )
        profile = FarmerProfile.objects.create(
            user=auth_user,
            full_name=full_name,
            phone=phone,
            village=village,
            district=district,
            state=state,
            primary_crop=primary_crop,
            preferred_language=preferred_language,
            id_type=id_type,
            id_last4=id_last4,
            profile_photo=uploaded_photo,
            verification_status=FarmerProfile.STATUS_PENDING,
        )
        log_audit_event(
            actor=auth_user,
            action="farmer_registered",
            entity_type="FarmerProfile",
            entity_id=profile.pk,
            summary=f"New farmer registration submitted by {full_name} ({profile.farmer_code}), status=pending.",
            metadata={"district": district, "farmer_code": profile.farmer_code},
        )
    return profile, []


@require_http_methods(["GET", "POST"])
def farmerregister(request):
    """Farmer registration — always creates accounts with verification_status='pending'."""
    if _get_approved_profile(request):
        return redirect("profile")

    form_data = {}
    if request.method == "POST":
        form_data = request.POST
        profile, errors = _create_farmer_account(
            request.POST,
            request.FILES.get("profile_photo") or request.FILES.get("profile"),
        )
        if profile is not None:
            messages.success(
                request,
                f"Application submitted! Your Farmer ID is {profile.farmer_code}. "
                "Your account is pending administrator verification before you can sign in.",
            )
            return render(
                request,
                "farmer/registration_submitted.html",
                {"profile": profile},
            )
        for err in errors:
            messages.error(request, err)

    return render(
        request,
        "farmer/farmer-register.html",
        {
            "form_data": form_data,
            "crops": Crop.objects.filter(is_active=True).order_by("name"),
        },
    )


def _authenticate_farmer(email_or_id: str, password: str):
    """Authenticate a farmer via email or Farmer ID and check verification_status."""
    ident = (email_or_id or "").strip()
    user_obj = None
    if ident.upper().startswith("CS-"):
        prof = FarmerProfile.objects.select_related("user").filter(farmer_code__iexact=ident).first()
        if prof:
            user_obj = prof.user
    else:
        user_obj = AuthUser.objects.filter(Q(email__iexact=ident) | Q(username__iexact=ident)).first()

    if user_obj is None:
        return None, None, "Invalid email/Farmer ID or password."

    authed = authenticate(username=user_obj.username, password=password)
    if authed is None:
        return None, None, "Invalid email/Farmer ID or password."

    profile = getattr(authed, "farmer_profile", None)
    if profile is None:
        if is_admin_portal_user(authed):
            return None, None, "Please use the Admin Portal sign-in for administrator accounts."
        return None, None, "No farmer profile is associated with this account."

    if profile.verification_status == FarmerProfile.STATUS_PENDING:
        return authed, profile, "Your registration is pending administrator approval. You can sign in once approved."
    if profile.verification_status == FarmerProfile.STATUS_REJECTED:
        reason = f" Reason: {profile.rejection_reason}" if profile.rejection_reason else ""
        return authed, profile, f"Your registration application was rejected.{reason}"
    if profile.verification_status == FarmerProfile.STATUS_SUSPENDED:
        reason = f" Reason: {profile.suspension_reason}" if profile.suspension_reason else ""
        return authed, profile, f"Your account has been suspended.{reason}"
    if profile.verification_status != FarmerProfile.STATUS_APPROVED:
        return authed, profile, "Your account is not currently approved for access."

    return authed, profile, None


@require_http_methods(["GET", "POST"])
def farmerlogin(request):
    """Farmer login — strictly blocks pending, rejected, and suspended farmers."""
    if _get_approved_profile(request):
        return redirect("index")

    next_url = request.GET.get("next") or request.POST.get("next") or "/"
    if not url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        next_url = "/"

    if request.method == "POST":
        email_or_id = (request.POST.get("email") or "").strip()
        password = request.POST.get("password") or ""

        if is_rate_limited(request, "farmer_login", email_or_id):
            messages.error(request, "Too many failed login attempts. Please wait a few minutes and try again.")
            return render(request, "farmer/farmer-login.html", {"next": next_url})

        authed, profile, err = _authenticate_farmer(email_or_id, password)
        if err:
            record_failed_attempt(request, "farmer_login", email_or_id)
            messages.error(request, err)
            return render(
                request,
                "farmer/farmer-login.html",
                {
                    "next": next_url,
                    "status_banner": profile.verification_status if profile else "",
                    "email": email_or_id,
                },
            )

        clear_failed_attempts(request, "farmer_login", email_or_id)
        login(request, authed)
        messages.success(request, f"Welcome back, {profile.full_name} ({profile.farmer_code})!")
        return redirect(next_url)

    return render(request, "farmer/farmer-login.html", {"next": next_url})


def user_logout(request):
    logout(request)
    messages.info(request, "You have been signed out.")
    return redirect("index")


@approved_farmer_required
@require_http_methods(["GET", "POST"])
def profile(request):
    """Farmer profile view and update (approved farmers only)."""
    farmer = request.user.farmer_profile
    if request.method == "POST":
        full_name = (request.POST.get("full_name") or "").strip()
        phone = "".join(ch for ch in (request.POST.get("phone") or "") if ch.isdigit())
        district = (request.POST.get("district") or "").strip()
        village = (request.POST.get("village") or "").strip()
        state = (request.POST.get("state") or "").strip()
        primary_crop = (request.POST.get("primary_crop") or farmer.primary_crop).strip()
        preferred_language = (request.POST.get("preferred_language") or farmer.preferred_language).strip()
        id_type = (request.POST.get("id_type") or farmer.id_type).strip()
        id_last4 = "".join(ch for ch in (request.POST.get("id_last4") or "") if ch.isdigit())
        photo = request.FILES.get("profile_photo")

        errors = []
        if not full_name:
            errors.append("Name cannot be empty.")
        if len(phone) != 10:
            errors.append("Phone number must be 10 digits.")
        if not district:
            errors.append("District cannot be empty.")
        if id_last4 and len(id_last4) != 4:
            errors.append("ID last 4 digits must be 4 numbers.")
        if photo is not None:
            ok, img_err = _validate_photo_upload(photo)
            if not ok:
                errors.append(img_err)

        if errors:
            for e in errors:
                messages.error(request, e)
        else:
            farmer.full_name = full_name
            farmer.phone = phone
            farmer.district = district
            farmer.village = village
            farmer.state = state
            farmer.primary_crop = primary_crop
            if preferred_language in dict(FarmerProfile.LANGUAGE_CHOICES):
                farmer.preferred_language = preferred_language
            if id_type in dict(FarmerProfile.ID_TYPE_CHOICES):
                farmer.id_type = id_type
            farmer.id_last4 = id_last4
            if photo is not None:
                farmer.profile_photo = photo
            farmer.save()
            messages.success(request, "Profile updated successfully.")
            return redirect("profile")

    pred_count = CropPrediction.objects.filter(farmer_profile=farmer).count()
    return render(
        request,
        "farmer/myprofile.html",
        {
            "farmer": farmer,
            "pred_count": pred_count,
            "crops": Crop.objects.filter(is_active=True).order_by("name"),
        },
    )


@approved_farmer_required
def dashboard(request):
    """Farmer's own prediction history (/my-predictions/ and /farmer-dashboard/)."""
    farmer = request.user.farmer_profile
    crop_filter = request.GET.get("crop", "").strip()
    qs = CropPrediction.objects.filter(farmer_profile=farmer).select_related("crop").order_by("-timestamp")
    if crop_filter:
        qs = qs.filter(crop_label__iexact=crop_filter)

    paginator = Paginator(qs, 12)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "farmer/my_predictions.html",
        {
            "farmer": farmer,
            "predictions": page_obj,
            "crop_filter": crop_filter,
            "crops": Crop.objects.filter(is_active=True).order_by("name"),
            "inference_status": get_inference_status(),
        },
    )


def _run_and_record_prediction(farmer: FarmerProfile, uploaded_image, crop_label: str):
    """Validate image, store CropPrediction safely, and execute lazy ML inference."""
    valid, err_msg, quality_warnings = inspect_image_quality(uploaded_image)
    if not valid:
        return None, None, err_msg

    crop_obj = Crop.objects.filter(Q(slug__iexact=crop_label) | Q(name__iexact=crop_label)).first()
    crop_name = crop_obj.name if crop_obj else (crop_label or "Unknown Crop")

    pred_record = CropPrediction.objects.create(
        farmer_profile=farmer,
        crop=crop_obj,
        crop_label=crop_name,
        uploaded_image=uploaded_image,
        plant_type=crop_name,
        predicted_disease="",
        confidence=None,
        model_version="",
        inference_status="pending",
        growth_tips="",
        care_tips="",
        pesticide_suggestions="",
        recommendation_snapshot="",
    )

    outcome = predict_crop_disease(
        pred_record.uploaded_image.path,
        quality_warnings=quality_warnings,
        crop_hint=crop_name,
    )
    if not outcome.available:
        pred_record.inference_status = "unavailable"
        pred_record.model_version = "unavailable"
        pred_record.recommendation_snapshot = outcome.error_message
        pred_record.save(update_fields=["inference_status", "model_version", "recommendation_snapshot"])
        return pred_record, outcome, None

    matched_disease = _find_disease_guidance(outcome.predicted_disease, crop_obj)
    if matched_disease:
        symptoms = matched_disease.symptoms
        treatment = matched_disease.treatment_guidance
        prevention = matched_disease.prevention
        snapshot = f"Symptoms: {symptoms}\nTreatment: {treatment}\nPrevention: {prevention}"
    else:
        symptoms = "Compare visible spots, yellowing, or blight patterns against healthy foliage."
        treatment = "Consult your nearest Krishi Vigyan Kendra (KVK) or agriculture officer before spraying."
        prevention = "Maintain clean field sanitation, balanced nutrition, and proper spacing."
        snapshot = f"Guidance: {treatment}"

    pred_record.plant_type = outcome.predicted_disease
    pred_record.predicted_disease = outcome.predicted_disease
    pred_record.confidence = outcome.confidence
    pred_record.model_version = outcome.model_version
    pred_record.inference_status = "completed"
    pred_record.growth_tips = prevention
    pred_record.care_tips = symptoms
    pred_record.pesticide_suggestions = treatment
    pred_record.recommendation_snapshot = snapshot
    pred_record.save()
    return pred_record, outcome, None


@approved_farmer_required
@require_http_methods(["GET", "POST"])
def cropdisease(request):
    """Dedicated disease-detection page for approved farmers."""
    farmer = request.user.farmer_profile
    inference_status = get_inference_status()
    crops = Crop.objects.filter(is_active=True).order_by("name")
    prediction_record = None
    outcome = None

    if request.method == "POST":
        uploaded = request.FILES.get("image")
        crop_label = (request.POST.get("crop") or farmer.primary_crop or "Rice").strip()
        if not uploaded:
            messages.error(request, "Please select or capture a leaf photograph first.")
        else:
            prediction_record, outcome, validation_err = _run_and_record_prediction(
                farmer, uploaded, crop_label
            )
            if validation_err:
                messages.error(request, validation_err)
            elif outcome and not outcome.available:
                messages.warning(request, outcome.error_message)
            else:
                messages.success(request, "Leaf analysis completed and saved to your prediction history.")

    return render(
        request,
        "farmer/cropdisease.html",
        {
            "farmer": farmer,
            "crops": crops,
            "inference_status": inference_status,
            "prediction_record": prediction_record,
            "outcome": outcome,
        },
    )


@approved_farmer_required
@require_http_methods(["GET", "POST"])
def feedback(request):
    """Farmer feedback & support messages linked to FarmerProfile."""
    farmer = request.user.farmer_profile
    if request.method == "POST":
        subject = (request.POST.get("subject") or "General Feedback").strip()[:150]
        comments = (request.POST.get("additional_comments") or "").strip()
        try:
            rating = int(request.POST.get("rating", 5))
        except (TypeError, ValueError):
            rating = 5
        rating = max(1, min(5, rating))

        if not comments:
            messages.error(request, "Please write your message or feedback before submitting.")
        else:
            Feedback.objects.create(
                farmer_profile=farmer,
                user_name=farmer.full_name,
                user_email=request.user.email,
                subject=subject or "General Feedback",
                rating=rating,
                additional_comments=comments,
                status=Feedback.STATUS_NEW,
            )
            messages.success(request, "Thank you! Your message has been sent to the CropSathi support team.")
            return redirect("farmer_feedback")

    my_feedback = Feedback.objects.filter(farmer_profile=farmer).order_by("-created_at")
    return render(
        request,
        "farmer/farmer-feedback.html",
        {
            "farmer": farmer,
            "my_feedback": my_feedback,
        },
    )


@ensure_csrf_cookie
@require_http_methods(["GET", "POST"])
def chatbot(request):
    """Dedicated AI Mentor page."""
    farmer = _get_approved_profile(request)
    if request.method == "POST":
        user_message = (request.POST.get("message") or "").strip()
        language = (request.POST.get("language") or (farmer.preferred_language if farmer else "en")).strip()
        if user_message:
            result = ask_crop_mentor(user_message, language=language)
            _record_ai_turn(request, farmer, language, user_message, result)
            return redirect("chatbot")

    conversations = _get_ai_history(request, farmer, limit=50)

    return render(
        request,
        "farmer/chatbot.html",
        {
            "farmer": farmer,
            "conversations": conversations,
        },
    )


# ---------- JSON APIs for CropSathi Interactive Experience ----------

@require_GET
def api_health(request):
    """GET /api/health/ — database connectivity and ML inference readiness probe."""
    db_ok = True
    db_error = ""
    try:
        connection.ensure_connection()
    except Exception as exc:
        db_ok = False
        db_error = str(exc)

    inference = get_inference_status()
    payload = {
        "status": "ok" if db_ok else "degraded",
        "database": {"ok": db_ok, "error": db_error} if not db_ok else {"ok": True},
        "inference": {
            "ready": inference["inference_ready"],
            "mock_mode": inference.get("mock_mode", False),
            "model_version": inference["model_version"],
            "model_file_present": inference["model_file_present"],
            "tensorflow_installed": inference["tensorflow_installed"],
        },
    }
    return JsonResponse(payload, status=200 if db_ok else 503)


@require_POST
def api_farmer_register(request):
    """POST /api/farmer/register/ — create a pending farmer application."""
    payload = request.POST or {}
    if not payload and request.content_type == "application/json":
        import json

        try:
            payload = json.loads(request.body.decode("utf-8"))
        except Exception:
            return JsonResponse({"error": "Invalid JSON payload."}, status=400)

    profile, errors = _create_farmer_account(payload, request.FILES.get("profile_photo"))
    if errors:
        return JsonResponse({"errors": errors}, status=400)
    return JsonResponse(
        {
            "message": "Registration submitted and awaiting admin approval.",
            "farmer_code": profile.farmer_code,
            "verification_status": profile.verification_status,
        },
        status=201,
    )


@require_POST
def api_auth_login(request):
    """POST /api/auth/login/ — authenticate an approved farmer."""
    import json

    if request.content_type == "application/json":
        try:
            data = json.loads(request.body.decode("utf-8"))
        except Exception:
            return JsonResponse({"error": "Invalid JSON payload."}, status=400)
    else:
        data = request.POST

    email_or_id = (data.get("email") or data.get("username") or "").strip()
    password = data.get("password") or ""

    if is_rate_limited(request, "farmer_login", email_or_id):
        return JsonResponse({"error": "Too many failed login attempts. Try again later."}, status=429)

    authed, profile, err = _authenticate_farmer(email_or_id, password)
    if err:
        record_failed_attempt(request, "farmer_login", email_or_id)
        status_code = 403 if profile and profile.verification_status != FarmerProfile.STATUS_APPROVED else 401
        return JsonResponse(
            {
                "error": err,
                "verification_status": profile.verification_status if profile else None,
            },
            status=status_code,
        )

    clear_failed_attempts(request, "farmer_login", email_or_id)
    login(request, authed)
    return JsonResponse(
        {
            "message": "Signed in successfully.",
            "farmer": {
                "farmer_code": profile.farmer_code,
                "full_name": profile.full_name,
                "district": profile.district,
                "primary_crop": profile.primary_crop,
                "verification_status": profile.verification_status,
            },
        }
    )


@require_POST
def api_auth_logout(request):
    logout(request)
    return JsonResponse({"message": "Signed out."})


@approved_farmer_required
@require_POST
def api_diagnose(request):
    """POST /api/diagnose/ — server-side leaf disease prediction for approved farmers."""
    farmer = request.user.farmer_profile
    uploaded = request.FILES.get("image")
    crop_label = (request.POST.get("crop") or farmer.primary_crop or "Rice").strip()
    if not uploaded:
        return JsonResponse({"error": "Please attach a leaf image."}, status=400)

    record, outcome, validation_err = _run_and_record_prediction(farmer, uploaded, crop_label)
    if validation_err:
        return JsonResponse({"error": validation_err}, status=400)

    if not outcome.available:
        return JsonResponse(
            {
                "available": False,
                "prediction_id": record.pk,
                "error": outcome.error_message,
                "quality_warnings": outcome.quality_warnings,
            },
            status=503,
        )

    return JsonResponse(
        {
            "available": True,
            "prediction_id": record.pk,
            "predicted_disease": record.predicted_disease,
            "confidence": record.confidence,
            "confidence_pct": round((record.confidence or 0) * 100, 1),
            "model_version": record.model_version,
            "top_predictions": outcome.top_predictions,
            "quality_warnings": outcome.quality_warnings,
            "symptoms": record.care_tips,
            "treatment": record.pesticide_suggestions,
            "prevention": record.growth_tips,
        }
    )


@require_http_methods(["GET", "POST"])
def api_mentor(request):
    """GET/POST /api/mentor/ — CropSathi AI mentor endpoint with persistent history."""
    import json

    farmer = _get_approved_profile(request)
    if request.method == "GET":
        return JsonResponse({"history": _get_ai_history(request, farmer, limit=30)})

    if request.content_type == "application/json":
        try:
            data = json.loads(request.body.decode("utf-8"))
        except Exception:
            return JsonResponse({"error": "Invalid JSON."}, status=400)
    else:
        data = request.POST

    message = (data.get("message") or "").strip()
    language = (data.get("language") or (farmer.preferred_language if farmer else "en")).strip()
    if not message:
        return JsonResponse({"error": "Message is required."}, status=400)

    result = ask_crop_mentor(message, language=language)
    created_at = _record_ai_turn(request, farmer, language, message, result)
    return JsonResponse(
        {
            "reply": result["reply"],
            "source": result["source"],
            "language": language,
            "created_at": created_at,
        }
    )


@approved_farmer_required
@require_http_methods(["GET", "POST"])
def api_community(request):
    """GET/POST /api/community/ — village group & Farmer ID direct chat."""
    farmer = request.user.farmer_profile
    default_room = f"g_{slugify(farmer.district) or 'general'}"

    if request.method == "POST":
        import json

        try:
            data = json.loads(request.body.decode("utf-8"))
        except Exception:
            data = request.POST

        action = (data.get("action") or "send").strip()
        if action == "start_dm":
            target_code = (data.get("farmer_code") or "").strip().upper()
            target = FarmerProfile.objects.filter(
                farmer_code=target_code,
                verification_status=FarmerProfile.STATUS_APPROVED,
            ).first()
            if not target or target.pk == farmer.pk:
                return JsonResponse({"error": "Approved farmer ID not found."}, status=404)
            pair = sorted([farmer.farmer_code, target.farmer_code])
            room_id = f"dm_{pair[0]}_{pair[1]}"
            return JsonResponse(
                {
                    "room_id": room_id,
                    "peer": {
                        "farmer_code": target.farmer_code,
                        "full_name": target.full_name,
                        "district": target.district,
                        "primary_crop": target.primary_crop,
                    },
                }
            )

        room_id = (data.get("room_id") or default_room).strip()[:80]
        msg_text = (data.get("message") or "").strip()
        if not msg_text:
            return JsonResponse({"error": "Message cannot be empty."}, status=400)

        recipient = None
        if room_id.startswith("dm_"):
            parts = room_id.split("_")
            if len(parts) == 3 and farmer.farmer_code in parts[1:]:
                other_code = parts[2] if parts[1] == farmer.farmer_code else parts[1]
                recipient = FarmerProfile.objects.filter(
                    farmer_code=other_code,
                    verification_status=FarmerProfile.STATUS_APPROVED,
                ).first()
                if recipient is None:
                    return JsonResponse({"error": "Recipient farmer not found."}, status=404)
            else:
                return JsonResponse({"error": "Unauthorized chat room."}, status=403)
        elif not room_id.startswith("g_"):
            return JsonResponse({"error": "Invalid room ID."}, status=400)

        created = CommunityMessage.objects.create(
            room_id=room_id,
            sender=farmer,
            recipient=recipient,
            message=msg_text[:1000],
        )
        return JsonResponse(
            {
                "id": created.pk,
                "room_id": created.room_id,
                "sender_code": farmer.farmer_code,
                "sender_name": farmer.full_name,
                "message": created.message,
                "created_at": created.created_at.strftime("%H:%M"),
            },
            status=201,
        )

    room_id = (request.GET.get("room") or default_room).strip()
    current_room_title = "Village Group"
    current_room_sub = farmer.district
    active_dm_peer = None
    if room_id.startswith("dm_"):
        parts = room_id.split("_")
        if len(parts) != 3 or farmer.farmer_code not in parts[1:]:
            return JsonResponse({"error": "Unauthorized room."}, status=403)
        other_code = parts[2] if parts[1] == farmer.farmer_code else parts[1]
        active_dm_peer = FarmerProfile.objects.filter(
            farmer_code=other_code,
            verification_status=FarmerProfile.STATUS_APPROVED,
        ).first()
        if active_dm_peer is None:
            return JsonResponse({"error": "Peer farmer not found."}, status=404)
        current_room_title = active_dm_peer.full_name
        current_room_sub = active_dm_peer.farmer_code
    elif not room_id.startswith("g_"):
        room_id = default_room

    nearby = list(
        FarmerProfile.objects.filter(
            verification_status=FarmerProfile.STATUS_APPROVED,
            district__iexact=farmer.district,
        )
        .exclude(pk=farmer.pk)
        .values("farmer_code", "full_name", "district", "primary_crop")[:20]
    )

    dm_rooms_qs = (
        CommunityMessage.objects.filter(
            Q(sender=farmer) | Q(recipient=farmer),
            room_id__startswith="dm_",
        )
        .select_related("sender", "recipient")
        .order_by("-created_at")
    )
    dm_rooms = {}
    for m in dm_rooms_qs:
        if m.room_id not in dm_rooms:
            peer = m.recipient if m.sender_id == farmer.pk else m.sender
            if peer:
                dm_rooms[m.room_id] = {
                    "room_id": m.room_id,
                    "name": peer.full_name,
                    "sub": peer.farmer_code,
                }
    if active_dm_peer and room_id not in dm_rooms:
        dm_rooms[room_id] = {
            "room_id": room_id,
            "name": active_dm_peer.full_name,
            "sub": active_dm_peer.farmer_code,
        }

    recent_messages = list(
        CommunityMessage.objects.filter(room_id=room_id)
        .select_related("sender")
        .order_by("-created_at")[:150]
    )[::-1]
    messages_list = [
        {
            "id": m.pk,
            "sender_code": m.sender.farmer_code,
            "sender_name": m.sender.full_name,
            "is_me": m.sender_id == farmer.pk,
            "message": m.message,
            "created_at": timezone.localtime(m.created_at).strftime("%H:%M"),
        }
        for m in recent_messages
    ]

    return JsonResponse(
        {
            "default_room": default_room,
            "current_room": room_id,
            "current_room_title": current_room_title,
            "current_room_sub": current_room_sub,
            "nearby_farmers": nearby,
            "dm_rooms": list(dm_rooms.values()),
            "messages": messages_list,
        }
    )


@require_http_methods(["GET", "POST", "DELETE"])
def api_market(request):
    """GET public farmer market listings; POST/DELETE for approved farmers."""
    if request.method == "GET":
        cat = request.GET.get("category", "all").strip()
        qs = MarketListing.objects.select_related("farmer").filter(is_active=True)
        if cat and cat != "all":
            qs = qs.filter(category=cat)

        me = _get_approved_profile(request)
        listings = [
            {
                "id": item.pk,
                "category": item.category,
                "item_name": item.item_name,
                "quantity": float(item.quantity),
                "unit": item.unit,
                "price": float(item.price),
                "seller_name": item.farmer.full_name,
                "seller_code": item.farmer.farmer_code,
                "district": item.farmer.district,
                "is_mine": bool(me and item.farmer_id == me.pk),
            }
            for item in qs[:60]
        ]

        averages = list(
            qs.values("item_name", "unit")
            .annotate(avg_price=Avg("price"), listing_count=Count("id"))
            .order_by("-listing_count")[:6]
        )
        return JsonResponse({"listings": listings, "averages": averages})

    farmer = _get_approved_profile(request)
    if not farmer:
        return JsonResponse({"error": "Please sign in as an approved farmer to post or remove listings."}, status=401)

    if request.method == "DELETE":
        raw_id = request.GET.get("id")
        try:
            listing_id = int(raw_id)
        except (TypeError, ValueError):
            return JsonResponse({"error": "Valid listing id is required."}, status=400)
        listing = get_object_or_404(MarketListing, pk=listing_id, farmer=farmer)
        listing.is_active = False
        listing.save(update_fields=["is_active"])
        return JsonResponse({"deleted": True})

    import json

    try:
        data = json.loads(request.body.decode("utf-8"))
    except Exception:
        data = request.POST

    item_name = (data.get("item_name") or "").strip()[:80]
    category = (data.get("category") or "crop").strip()
    unit = (data.get("unit") or "q").strip()
    try:
        quantity = Decimal(str(data.get("quantity", "")))
        price = Decimal(str(data.get("price", "")))
    except (InvalidOperation, TypeError):
        return JsonResponse({"error": "Enter valid numeric quantity and price."}, status=400)

    if (
        not item_name
        or not quantity.is_finite()
        or not price.is_finite()
        or quantity <= 0
        or price <= 0
    ):
        return JsonResponse({"error": "Item, positive quantity, and positive price are required."}, status=400)
    if category not in dict(MarketListing.CATEGORY_CHOICES):
        category = "other"
    if unit not in dict(MarketListing.UNIT_CHOICES):
        unit = "q"

    listing = MarketListing.objects.create(
        farmer=farmer,
        category=category,
        item_name=item_name,
        quantity=quantity,
        unit=unit,
        price=price,
    )
    return JsonResponse({"id": listing.pk, "message": "Listing published."}, status=201)


@require_GET
def protected_media(request, path: str):
    """Serve private farmer media only to authorized admins or the owning farmer."""
    if not request.user.is_authenticated:
        return HttpResponseForbidden("Authentication required to view uploaded media.")

    try:
        full_path = safe_join(str(settings.MEDIA_ROOT), path)
    except Exception:
        raise Http404("Invalid media path.")

    if not os.path.isfile(full_path):
        raise Http404("File not found.")

    norm_path = path.replace("\\", "/").lstrip("/")
    is_admin = is_admin_portal_user(request.user)
    farmer = getattr(request.user, "farmer_profile", None)

    allowed = False
    if is_admin:
        allowed = True
    elif farmer and farmer.verification_status == FarmerProfile.STATUS_APPROVED:
        if norm_path.startswith("images/crop_predictions/"):
            allowed = CropPrediction.objects.filter(
                farmer_profile=farmer,
                uploaded_image=norm_path,
            ).exists()
        elif norm_path.startswith("images/user/"):
            allowed = (
                bool(farmer.profile_photo and farmer.profile_photo.name == norm_path)
                or FarmerProfile.objects.filter(
                    verification_status=FarmerProfile.STATUS_APPROVED,
                    profile_photo=norm_path,
                ).exists()
            )

    if not allowed:
        return HttpResponseForbidden("You do not have permission to access this file.")

    content_type, _ = mimetypes.guess_type(full_path)
    return FileResponse(open(full_path, "rb"), content_type=content_type or "application/octet-stream")


# Legacy route helpers redirecting safely
def adminlogin(request):
    return redirect("adminportal:login")


def admin_login(request):
    return redirect("adminportal:login")


def expertlogin(request):
    return redirect("adminportal:login")
