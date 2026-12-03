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
from django.core.files.storage import default_storage
from django.core.paginator import Paginator
from django.db import IntegrityError, connection, transaction
from django.db.models import Avg, Count, Q
from django.http import FileResponse, Http404, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils._os import safe_join
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.text import slugify
from django.views.decorators.csrf import ensure_csrf_cookie
from PIL import Image
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from adminportal.roles import (
    approved_farmer_required,
    clear_failed_attempts,
    consume_rate_limit,
    is_admin_portal_user,
    is_rate_limited,
    log_audit_event,
    record_failed_attempt,
)
from farmerapp.ai_service import LANG_NAMES, ask_crop_mentor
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

    try:
        with transaction.atomic():
            if AuthUser.objects.select_for_update().filter(Q(username__iexact=email) | Q(email__iexact=email)).exists():
                return None, ["An account with this email already exists."]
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
                full_name=full_name[:120],
                phone=phone,
                village=village[:100],
                district=district[:100],
                state=state[:100],
                primary_crop=primary_crop[:60],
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
    except IntegrityError:
        return None, ["An account with this email already exists."]
    return profile, []


@require_http_methods(["GET", "POST"])
def farmerregister(request):
    """Farmer registration — always creates accounts with verification_status='pending'."""
    if _get_approved_profile(request):
        return redirect("profile")

    form_data = {}
    if request.method == "POST":
        form_data = request.POST
        if consume_rate_limit(request, "farmer_register", limit=10, window=600):
            messages.error(request, "Too many registration attempts. Please wait a few minutes and try again.")
            return render(
                request,
                "farmer/farmer-register.html",
                {"form_data": form_data, "crops": Crop.objects.filter(is_active=True).order_by("name")},
                status=429,
            )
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

    uploaded_image.seek(0)
    image_bytes = uploaded_image.read()
    uploaded_image.seek(0)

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
        pred_record.uploaded_image.name,
        quality_warnings=quality_warnings,
        crop_hint=crop_name,
        image_bytes=image_bytes,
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
        rate_ident = farmer.farmer_code if farmer else "guest"
        mentor_limit = 40 if farmer else 15
        if consume_rate_limit(request, "ai_mentor", identifier=rate_ident, limit=mentor_limit, window=300):
            messages.error(request, "Too many AI Mentor requests. Please wait a few minutes and try again.")
            return redirect("chatbot")

        user_message = (request.POST.get("message") or "").strip()
        raw_lang = (request.POST.get("language") or (farmer.preferred_language if farmer else "en")).strip().lower()
        language = raw_lang if raw_lang in LANG_NAMES else "en"

        if not user_message:
            messages.error(request, "Please enter a question before submitting.")
            return redirect("chatbot")
        if len(user_message) > MAX_MENTOR_MESSAGE_LENGTH:
            messages.error(request, f"Message cannot exceed {MAX_MENTOR_MESSAGE_LENGTH} characters.")
            return redirect("chatbot")

        result = ask_crop_mentor(user_message, language=language)
        if farmer:
            _record_ai_turn(request, farmer, language, user_message, result)
        else:
            messages.info(request, result["reply"])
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
        db_error = str(exc) if settings.DEBUG else "Database connection failed."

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
    if consume_rate_limit(request, "farmer_register", limit=10, window=600):
        return JsonResponse(
            {"error": "Too many registration attempts. Please try again later."},
            status=429,
        )
    payload = request.POST or {}
    if not payload and request.content_type and request.content_type.startswith("application/json"):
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


MAX_MENTOR_MESSAGE_LENGTH = 2000


@require_http_methods(["GET", "POST"])
def api_mentor(request):
    """GET/POST /api/mentor/ — CropSathi AI mentor endpoint with persistent history."""
    import json

    farmer = _get_approved_profile(request)
    if request.method == "GET":
        return JsonResponse({"history": _get_ai_history(request, farmer, limit=30)})

    rate_ident = farmer.farmer_code if farmer else "guest"
    mentor_limit = 40 if farmer else 15
    if consume_rate_limit(request, "ai_mentor", identifier=rate_ident, limit=mentor_limit, window=300):
        return JsonResponse(
            {"error": "Too many AI Mentor requests. Please wait a few minutes and try again."},
            status=429,
        )

    if request.content_type and request.content_type.startswith("application/json"):
        try:
            data = json.loads(request.body.decode("utf-8"))
        except Exception:
            return JsonResponse({"error": "Invalid JSON."}, status=400)
    else:
        data = request.POST

    raw_message = data.get("message")
    message = (str(raw_message) if raw_message is not None else "").strip()
    if not message:
        return JsonResponse({"error": "Message is required."}, status=400)
    if len(message) > MAX_MENTOR_MESSAGE_LENGTH:
        return JsonResponse(
            {"error": f"Message cannot exceed {MAX_MENTOR_MESSAGE_LENGTH} characters."},
            status=400,
        )

    raw_lang = data.get("language")
    default_lang = farmer.preferred_language if farmer else "en"
    language = default_lang if raw_lang is None or str(raw_lang).strip() == "" else str(raw_lang).strip().lower()
    if language not in LANG_NAMES:
        return JsonResponse(
            {"error": f"Unsupported language code '{language}'."},
            status=400,
        )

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


COMMUNITY_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
COMMUNITY_DOC_EXTS = {".pdf", ".txt", ".csv", ".doc", ".docx"}


def _validate_community_attachment(uploaded_file) -> tuple[bool, str, str]:
    """Validate chat file size, safe extension, and image integrity."""
    if uploaded_file is None:
        return True, "", ""
    max_bytes = getattr(settings, "MAX_UPLOAD_SIZE_BYTES", 5 * 1024 * 1024)
    if uploaded_file.size > max_bytes:
        return False, "", "Attached file exceeds the 5 MB limit."
    ext = Path(uploaded_file.name or "").suffix.lower()
    if ext in COMMUNITY_IMAGE_EXTS:
        try:
            uploaded_file.seek(0)
            with Image.open(uploaded_file) as im:
                im.verify()
        except Exception:
            return False, "", "Attached image is corrupted or unsupported."
        finally:
            uploaded_file.seek(0)
        return True, "image", ""
    if ext in COMMUNITY_DOC_EXTS:
        return True, ("pdf" if ext == ".pdf" else "file"), ""
    return (
        False,
        "",
        "Unsupported file type. Allowed: JPG, PNG, WebP, PDF, TXT, CSV, DOC, DOCX.",
    )


def _serialize_community_message(m: CommunityMessage, viewer_farmer: FarmerProfile) -> dict:
    local_dt = timezone.localtime(m.created_at)
    return {
        "id": m.pk,
        "room_id": m.room_id,
        "sender_code": m.sender.farmer_code,
        "sender_name": m.sender.full_name,
        "is_me": m.sender_id == viewer_farmer.pk,
        "message": m.message,
        "attachment_url": m.attachment.url if m.attachment else "",
        "attachment_name": m.attachment_name or "",
        "attachment_kind": m.attachment_kind or "",
        "attachment_size": m.attachment_size or 0,
        "created_at": local_dt.strftime("%I:%M %p").lstrip("0"),
        "created_date": local_dt.strftime("%d %b %Y"),
        "created_at_iso": local_dt.isoformat(),
    }


def _validate_community_room(
    farmer: FarmerProfile, room_id: str, default_room: str
) -> tuple[FarmerProfile | None, str, int]:
    """Validate group or direct-message room IDs for the authenticated farmer."""
    if not room_id:
        return None, "Invalid room ID.", 400
    if room_id.startswith("dm_"):
        parts = room_id.split("_")
        if len(parts) != 3 or farmer.farmer_code not in parts[1:]:
            return None, "Unauthorized chat room.", 403
        other_code = parts[2] if parts[1] == farmer.farmer_code else parts[1]
        if other_code == farmer.farmer_code:
            return None, "Self-chat is not allowed.", 403
        peer = FarmerProfile.objects.filter(
            farmer_code=other_code,
            verification_status=FarmerProfile.STATUS_APPROVED,
        ).first()
        if peer is None:
            return None, "Recipient farmer not found.", 404
        expected_room = "dm_" + "_".join(sorted([farmer.farmer_code, peer.farmer_code]))
        if room_id != expected_room:
            return None, "Unauthorized chat room.", 403
        return peer, "", 200
    if room_id != default_room:
        if room_id.startswith("g_"):
            return None, "Unauthorized village group.", 403
        return None, "Invalid room ID.", 400
    return None, "", 200


@approved_farmer_required
@require_http_methods(["GET", "POST"])
def api_community(request):
    """GET/POST /api/community/ — real-time village group & Farmer ID direct chat with file sharing."""
    farmer = request.user.farmer_profile
    default_room = f"g_{slugify(farmer.district) or 'general'}"

    if request.method == "POST":
        import json

        if request.content_type and request.content_type.startswith("application/json"):
            try:
                data = json.loads(request.body.decode("utf-8"))
            except Exception:
                return JsonResponse({"error": "Invalid JSON."}, status=400)
        else:
            data = request.POST

        action = (data.get("action") or "send").strip()
        if action == "start_dm":
            target_code = (data.get("farmer_code") or "").strip().upper()
            target = FarmerProfile.objects.filter(
                farmer_code=target_code,
                verification_status=FarmerProfile.STATUS_APPROVED,
            ).first()
            if not target:
                return JsonResponse({"error": "Approved farmer ID not found."}, status=404)
            if target.pk == farmer.pk:
                return JsonResponse({"error": "Self-chat is not allowed."}, status=403)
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
        uploaded_file = request.FILES.get("file")

        if not msg_text and not uploaded_file:
            return JsonResponse({"error": "Enter a message or attach a file."}, status=400)

        ok, att_kind, att_err = _validate_community_attachment(uploaded_file)
        if not ok:
            return JsonResponse({"error": att_err}, status=400)

        recipient, err_msg, err_status = _validate_community_room(farmer, room_id, default_room)
        if err_msg:
            return JsonResponse({"error": err_msg}, status=err_status)

        created = CommunityMessage.objects.create(
            room_id=room_id,
            sender=farmer,
            recipient=recipient,
            message=msg_text[:1000],
            attachment=uploaded_file,
            attachment_name=Path(uploaded_file.name).name[:160] if uploaded_file else "",
            attachment_kind=att_kind,
            attachment_size=uploaded_file.size if uploaded_file else None,
        )
        return JsonResponse(_serialize_community_message(created, farmer), status=201)

    room_id = (request.GET.get("room") or default_room).strip()[:80]
    active_dm_peer, err_msg, err_status = _validate_community_room(farmer, room_id, default_room)
    if err_msg:
        return JsonResponse({"error": err_msg}, status=err_status)

    current_room_title = active_dm_peer.full_name if active_dm_peer else "Village Group"
    current_room_sub = active_dm_peer.farmer_code if active_dm_peer else farmer.district

    after_id_raw = request.GET.get("after_id")
    msg_qs = CommunityMessage.objects.filter(room_id=room_id).select_related("sender")
    if after_id_raw:
        try:
            after_id = int(after_id_raw)
            msg_qs = msg_qs.filter(id__gt=after_id)
        except ValueError:
            pass
        messages_list = [
            _serialize_community_message(m, farmer)
            for m in msg_qs.order_by("created_at", "id")[:100]
        ]
        return JsonResponse(
            {
                "current_room": room_id,
                "server_time": timezone.localtime(timezone.now()).strftime("%I:%M:%S %p").lstrip("0"),
                "messages": messages_list,
            }
        )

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

    recent_msgs = list(msg_qs.order_by("-created_at", "-id")[:150])[::-1]
    messages_list = [_serialize_community_message(m, farmer) for m in recent_msgs]

    return JsonResponse(
        {
            "default_room": default_room,
            "current_room": room_id,
            "current_room_title": current_room_title,
            "current_room_sub": current_room_sub,
            "server_time": timezone.localtime(timezone.now()).strftime("%I:%M:%S %p").lstrip("0"),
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
        listings = []
        for item in qs[:60]:
            region_label = (item.farmer.state or "Verified Farmer Region").strip()
            listings.append(
                {
                    "id": item.pk,
                    "category": item.category,
                    "item_name": item.item_name,
                    "quantity": float(item.quantity),
                    "unit": item.unit,
                    "price": float(item.price),
                    "seller_name": item.farmer.full_name if me else "Verified Farmer",
                    "seller_code": item.farmer.farmer_code if me else None,
                    "district": item.farmer.district if me else region_label,
                    "is_mine": bool(me and item.farmer_id == me.pk),
                }
            )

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
    import posixpath

    if not request.user.is_authenticated:
        return HttpResponseForbidden("Authentication required to view uploaded media.")

    raw_clean = (path or "").replace("\\", "/")
    if "\x00" in raw_clean:
        raise Http404("Invalid media path.")
    norm_path = posixpath.normpath(raw_clean).lstrip("/")
    if not norm_path or norm_path == "." or norm_path.startswith("../") or "/../" in norm_path:
        raise Http404("Invalid media path.")

    is_admin = is_admin_portal_user(request.user)
    farmer = getattr(request.user, "farmer_profile", None)

    allowed = False
    is_chat_attachment = norm_path.startswith("community_files/")
    chat_msg = None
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
        elif is_chat_attachment:
            chat_msg = CommunityMessage.objects.filter(attachment=norm_path).first()
            if chat_msg:
                if chat_msg.room_id.startswith("dm_"):
                    parts = chat_msg.room_id.split("_")
                    allowed = len(parts) == 3 and farmer.farmer_code in parts[1:]
                elif chat_msg.room_id.startswith("g_"):
                    own_group = f"g_{slugify(farmer.district) or 'general'}"
                    allowed = chat_msg.room_id == own_group

    if not allowed:
        return HttpResponseForbidden("You do not have permission to access this file.")

    try:
        storage_file = default_storage.open(norm_path, "rb")
    except Exception:
        raise Http404("File not found.")

    content_type, _ = mimetypes.guess_type(norm_path)
    resp = FileResponse(storage_file, content_type=content_type or "application/octet-stream")
    resp["X-Content-Type-Options"] = "nosniff"
    resp["Cache-Control"] = "private, no-store"
    if is_chat_attachment and Path(norm_path).suffix.lower() not in COMMUNITY_IMAGE_EXTS:
        dl_name = (chat_msg.attachment_name if chat_msg and chat_msg.attachment_name else Path(norm_path).name).replace('"', "")
        resp["Content-Disposition"] = f'attachment; filename="{dl_name}"'
    return resp


# Legacy route helpers redirecting safely
def adminlogin(request):
    return redirect("adminportal:login")


def admin_login(request):
    return redirect("adminportal:login")


def expertlogin(request):
    return redirect("adminportal:login")
