import secrets
from django.conf import settings
from django.db import models
from django.utils import timezone


def generate_farmer_code() -> str:
    """Generate a readable CropSathi farmer identifier like CS-A7K9M2."""
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "CS-" + "".join(secrets.choice(alphabet) for _ in range(6))


class User(models.Model):
    """Legacy farmer table preserved for backwards compatibility with existing non-credential columns."""

    user_id = models.AutoField(primary_key=True)
    user_name = models.CharField(max_length=50)
    user_email = models.EmailField(max_length=50)
    user_phone = models.CharField(max_length=50)
    user_location = models.CharField(max_length=50, default="Unknown")
    user_profile = models.ImageField(upload_to="images/user")
    status = models.CharField(max_length=15, default="Pending")
    otp = models.CharField(max_length=6, default=0)

    class Meta:
        db_table = "User_details"

    def __str__(self) -> str:
        return f"{self.user_name} ({self.user_email})"


class FarmerProfile(models.Model):
    """Primary farmer profile linked one-to-one with Django's auth User."""

    STATUS_PENDING = "pending"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"
    STATUS_SUSPENDED = "suspended"

    VERIFICATION_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_REJECTED, "Rejected"),
        (STATUS_SUSPENDED, "Suspended"),
    ]

    LANGUAGE_CHOICES = [
        ("en", "English"),
        ("bn", "বাংলা"),
        ("hi", "हिन्दी"),
        ("mr", "मराठी"),
        ("kn", "ಕನ್ನಡ"),
    ]

    ID_TYPE_CHOICES = [
        ("Aadhaar", "Aadhaar"),
        ("Voter ID", "Voter ID"),
        ("Kisan ID", "Kisan ID"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="farmer_profile",
    )
    farmer_code = models.CharField(
        max_length=16,
        unique=True,
        default=generate_farmer_code,
        db_index=True,
    )
    full_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=20, db_index=True)
    village = models.CharField(max_length=100, blank=True, default="")
    district = models.CharField(max_length=100, db_index=True)
    state = models.CharField(max_length=100, blank=True, default="")
    primary_crop = models.CharField(max_length=60, default="rice")
    preferred_language = models.CharField(
        max_length=10,
        choices=LANGUAGE_CHOICES,
        default="en",
    )
    id_type = models.CharField(
        max_length=30,
        choices=ID_TYPE_CHOICES,
        default="Aadhaar",
    )
    id_last4 = models.CharField(max_length=4, blank=True, default="")
    profile_photo = models.ImageField(
        upload_to="images/user/",
        blank=True,
        null=True,
    )
    verification_status = models.CharField(
        max_length=20,
        choices=VERIFICATION_CHOICES,
        default=STATUS_PENDING,
        db_index=True,
    )
    submitted_at = models.DateTimeField(auto_now_add=True, db_index=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviewed_farmers",
    )
    rejection_reason = models.TextField(blank=True, default="")
    suspension_reason = models.TextField(blank=True, default="")
    legacy_user = models.OneToOneField(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="migrated_profile",
    )

    class Meta:
        db_table = "farmer_profiles"
        ordering = ["-submitted_at"]
        indexes = [
            models.Index(fields=["verification_status", "submitted_at"]),
            models.Index(fields=["district", "verification_status"]),
        ]

    def __str__(self) -> str:
        return f"{self.full_name} ({self.farmer_code})"

    @property
    def masked_phone(self) -> str:
        if not self.phone:
            return ""
        return "XXXXXX" + self.phone[-4:]


class Crop(models.Model):
    """Crop catalog managed via the CropSathi Admin Portal."""

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=100, unique=True)
    scientific_name = models.CharField(max_length=150, blank=True, default="")
    category = models.CharField(max_length=60, default="Food Crop")
    description = models.TextField(blank=True, default="")
    growing_season = models.CharField(max_length=100, blank=True, default="")
    supported_disease_classes = models.TextField(
        blank=True,
        default="",
        help_text="Comma-separated supported disease labels or codes.",
    )
    is_ml_supported = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Whether the currently shipped Inception CNN classifier covers this crop.",
    )
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "crops"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Disease(models.Model):
    """Disease knowledge base managed by Content Admins and reviewed before publishing."""

    STATUS_DRAFT = "draft"
    STATUS_PUBLISHED = "published"
    STATUS_ARCHIVED = "archived"

    PUBLICATION_CHOICES = [
        (STATUS_DRAFT, "Draft"),
        (STATUS_PUBLISHED, "Published"),
        (STATUS_ARCHIVED, "Archived"),
    ]

    crop = models.ForeignKey(Crop, on_delete=models.CASCADE, related_name="diseases")
    code = models.CharField(max_length=60, blank=True, default="", db_index=True)
    name = models.CharField(max_length=150, db_index=True)
    symptoms = models.TextField()
    prevention = models.TextField(blank=True, default="")
    treatment_guidance = models.TextField()
    publication_status = models.CharField(
        max_length=20,
        choices=PUBLICATION_CHOICES,
        default=STATUS_DRAFT,
        db_index=True,
    )
    reviewed_by_professional = models.CharField(max_length=120, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "diseases"
        ordering = ["crop__name", "name"]
        unique_together = [("crop", "name")]

    def __str__(self) -> str:
        return f"{self.crop.name} - {self.name}"


class CropPrediction(models.Model):
    """Crop disease prediction records linked to farmers and crops."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
    )
    farmer_profile = models.ForeignKey(
        FarmerProfile,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="predictions",
    )
    crop = models.ForeignKey(
        Crop,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="predictions",
    )
    crop_label = models.CharField(max_length=80, blank=True, default="", db_index=True)
    uploaded_image = models.ImageField(upload_to="images/crop_predictions/")
    plant_type = models.CharField(max_length=100)
    predicted_disease = models.CharField(max_length=160, blank=True, default="", db_index=True)
    confidence = models.FloatField(null=True, blank=True)
    model_version = models.CharField(max_length=80, blank=True, default="")
    inference_status = models.CharField(max_length=30, default="completed")
    growth_tips = models.TextField()
    care_tips = models.TextField()
    pesticide_suggestions = models.TextField()
    recommendation_snapshot = models.TextField(blank=True, default="")
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "crop_predictions"
        ordering = ["-timestamp"]
        indexes = [
            models.Index(fields=["crop_label", "timestamp"]),
            models.Index(fields=["predicted_disease", "timestamp"]),
        ]

    def __str__(self) -> str:
        label = self.predicted_disease or self.plant_type
        return f"{label} ({self.timestamp:%Y-%m-%d %H:%M})"


class Conversation(models.Model):
    """AI Mentor conversation records."""

    farmer_profile = models.ForeignKey(
        FarmerProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ai_conversations",
    )
    language = models.CharField(max_length=10, default="en")
    source = models.CharField(max_length=30, default="rule_mentor")
    user_message = models.TextField()
    bot_response = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"User: {self.user_message[:50]}"


class CommunityMessage(models.Model):
    """Farmer community village group and direct messages."""

    room_id = models.CharField(max_length=80, db_index=True)
    sender = models.ForeignKey(
        FarmerProfile,
        on_delete=models.CASCADE,
        related_name="sent_community_messages",
    )
    recipient = models.ForeignKey(
        FarmerProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="received_community_messages",
    )
    message = models.TextField(blank=True, default="")
    attachment = models.FileField(upload_to="community_files/", null=True, blank=True)
    attachment_name = models.CharField(max_length=160, blank=True, default="")
    attachment_kind = models.CharField(max_length=20, blank=True, default="")
    attachment_size = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "community_messages"
        ordering = ["created_at", "id"]

    def __str__(self) -> str:
        label = self.message[:40] if self.message else self.attachment_name
        return f"[{self.room_id}] {self.sender.full_name}: {label}"


class MarketListing(models.Model):
    """Direct farmer-to-farmer market deals for crops, seeds, and bio inputs."""

    CATEGORY_CHOICES = [
        ("crop", "Crop"),
        ("seed", "Seed"),
        ("bio", "Bio fertiliser"),
        ("chem", "Chemical fertiliser"),
        ("other", "Other"),
    ]

    UNIT_CHOICES = [
        ("q", "Quintal (q)"),
        ("kg", "Kilogram (kg)"),
        ("bag", "Bag"),
        ("L", "Litre (L)"),
    ]

    farmer = models.ForeignKey(
        FarmerProfile,
        on_delete=models.CASCADE,
        related_name="market_listings",
    )
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default="crop", db_index=True)
    item_name = models.CharField(max_length=80)
    quantity = models.DecimalField(max_digits=10, decimal_places=2)
    unit = models.CharField(max_length=10, choices=UNIT_CHOICES, default="q")
    price = models.DecimalField(max_digits=10, decimal_places=2)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "market_listings"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.item_name} - ₹{self.price}/{self.unit}"


class Feedback(models.Model):
    """Farmer feedback and support tickets."""

    STATUS_NEW = "new"
    STATUS_IN_PROGRESS = "in_progress"
    STATUS_RESOLVED = "resolved"

    STATUS_CHOICES = [
        (STATUS_NEW, "New"),
        (STATUS_IN_PROGRESS, "In Progress"),
        (STATUS_RESOLVED, "Resolved"),
    ]

    feedback_id = models.AutoField(primary_key=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    farmer_profile = models.ForeignKey(
        FarmerProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="feedback_entries",
    )
    user_name = models.CharField(max_length=80)
    user_email = models.EmailField(max_length=120)
    subject = models.CharField(max_length=150, blank=True, default="General Feedback")
    rating = models.IntegerField(default=5)
    additional_comments = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_NEW,
        db_index=True,
    )
    admin_notes = models.TextField(blank=True, default="")
    handled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="handled_feedback",
    )
    handled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "Feedback_details"
        ordering = ["-created_at", "-feedback_id"]

    def __str__(self) -> str:
        return f"{self.user_name} - {self.subject} ({self.status})"


class FarmerQuery(models.Model):
    """Legacy farmer query model preserved."""

    query_id = models.AutoField(primary_key=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    name = models.CharField(max_length=50)
    email = models.EmailField(max_length=50)
    contact_number = models.CharField(max_length=50)
    query_type = models.CharField(
        max_length=20,
        choices=[
            ("General", "General Inquiry"),
            ("Technical", "Technical Issue"),
            ("CropInfo", "Crop Information"),
        ],
    )
    crop_information = models.TextField()
    query_subject = models.CharField(
        max_length=20,
        choices=[
            ("PestControl", "Pest Control"),
            ("Fertilization", "Fertilization"),
            ("Disease", "Crop Disease"),
            ("Other", "Other"),
        ],
    )
    specific_issue = models.TextField()
    location = models.CharField(max_length=100)
    country = models.CharField(max_length=50)
    state = models.CharField(max_length=50)
    city = models.CharField(max_length=50)
    pin_code = models.CharField(max_length=10)
    longitude = models.FloatField(null=True, blank=True)
    latitude = models.FloatField(null=True, blank=True)
    weather_condition = models.CharField(max_length=50, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "Farmer_Query"


class Appointment(models.Model):
    """Legacy appointment model preserved."""

    name = models.CharField(max_length=50)
    age = models.IntegerField()
    address = models.TextField()
    contact_number = models.CharField(max_length=20)
    appointment_date = models.DateField()
    query_subject = models.CharField(
        max_length=20,
        choices=[
            ("PestControl", "Pest Control"),
            ("Fertilization", "Fertilization"),
            ("Disease", "Crop Disease"),
            ("Other", "Other"),
        ],
    )
    additional_info = models.TextField(blank=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    status = models.CharField(max_length=15, default="Pending")

    class Meta:
        db_table = "Appointment_details"
