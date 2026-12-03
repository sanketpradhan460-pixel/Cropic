import io
from unittest.mock import patch

from django.contrib.auth.models import User as AuthUser
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from adminportal.models import AuditLog
from adminportal.roles import (
    ROLE_ANALYST,
    ROLE_CONTENT_ADMIN,
    ROLE_SUPER_ADMIN,
    ROLE_VERIFICATION_ADMIN,
    ensure_admin_roles,
)
from farmerapp.models import Crop, CropPrediction, Disease, FarmerProfile, Feedback


def make_test_image(name="leaf.png", color=(40, 140, 50)):
    buf = io.BytesIO()
    img = Image.new("RGB", (120, 120), color=color)
    img.save(buf, format="PNG")
    buf.seek(0)
    return SimpleUploadedFile(name, buf.read(), content_type="image/png")


class CropSathiFarmerWorkflowTests(TestCase):
    def setUp(self):
        self.roles = ensure_admin_roles()
        self.crop = Crop.objects.create(
            name="Rice",
            slug="rice",
            category="Cereal",
            is_active=True,
        )
        self.published_disease = Disease.objects.create(
            crop=self.crop,
            code="brownspot",
            name="Brown spot",
            symptoms="Oval brown spots with yellow halo.",
            treatment_guidance="Consult KVK before spraying.",
            prevention="Use certified seed.",
            publication_status=Disease.STATUS_PUBLISHED,
        )
        self.draft_disease = Disease.objects.create(
            crop=self.crop,
            code="draftdis",
            name="Unreviewed Draft Disease",
            symptoms="Draft symptoms.",
            treatment_guidance="Draft guidance.",
            publication_status=Disease.STATUS_DRAFT,
        )

    def test_public_homepage_and_resources(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Crop<b>Sathi</b> AI")
        self.assertContains(resp, "https://agmarknet.gov.in")
        self.assertContains(resp, "https://enam.gov.in")
        self.assertContains(resp, "Diagnose a leaf")
        self.assertContains(resp, "AI Mentor")

        res_page = self.client.get(reverse("resources"))
        self.assertEqual(res_page.status_code, 200)
        self.assertContains(res_page, "Brown spot")
        self.assertNotContains(res_page, "Unreviewed Draft Disease")

    def test_registration_defaults_pending_and_blocks_login_until_approved(self):
        resp = self.client.post(
            reverse("register"),
            {
                "full_name": "Ramesh Mondal",
                "email": "ramesh@example.com",
                "phone": "9876543210",
                "district": "Jalpaiguri",
                "primary_crop": "rice",
                "preferred_language": "bn",
                "id_type": "Aadhaar",
                "id_last4": "4321",
                "password": "StrongPassword#2026",
                "confirm_password": "StrongPassword#2026",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Pending Approval")

        profile = FarmerProfile.objects.get(user__email="ramesh@example.com")
        self.assertEqual(profile.verification_status, FarmerProfile.STATUS_PENDING)
        self.assertTrue(profile.farmer_code.startswith("CS-"))
        self.assertTrue(
            AuditLog.objects.filter(action="farmer_registered", entity_id=str(profile.pk)).exists()
        )

        # Pending farmer cannot log in
        login_resp = self.client.post(
            reverse("login"),
            {"email": "ramesh@example.com", "password": "StrongPassword#2026"},
        )
        self.assertEqual(login_resp.status_code, 200)
        self.assertContains(login_resp, "pending administrator approval")
        self.assertFalse(login_resp.wsgi_request.user.is_authenticated)

        # Pending farmer cannot access protected pages
        self.assertEqual(self.client.get(reverse("profile")).status_code, 302)
        self.assertEqual(self.client.get(reverse("detect_disease")).status_code, 302)
        self.assertEqual(self.client.get(reverse("my_predictions")).status_code, 302)

        # Admin approves farmer
        ver_admin = AuthUser.objects.create_user(
            username="verifier1", password="AdminPassword#2026", is_staff=True
        )
        ver_admin.groups.add(self.roles[ROLE_VERIFICATION_ADMIN])
        self.client.force_login(ver_admin)

        approve_resp = self.client.post(
            reverse("adminportal:approve_registration", args=[profile.pk])
        )
        self.assertEqual(approve_resp.status_code, 302)
        profile.refresh_from_db()
        self.assertEqual(profile.verification_status, FarmerProfile.STATUS_APPROVED)
        self.assertEqual(profile.reviewed_by, ver_admin)
        self.assertIsNotNone(profile.reviewed_at)

        # Now farmer logs in and reaches protected routes
        self.client.logout()
        ok_login = self.client.post(
            reverse("login"),
            {"email": "ramesh@example.com", "password": "StrongPassword#2026"},
        )
        self.assertEqual(ok_login.status_code, 302)
        self.assertEqual(self.client.get(reverse("profile")).status_code, 200)
        self.assertEqual(self.client.get(reverse("detect_disease")).status_code, 200)
        self.assertEqual(self.client.get(reverse("my_predictions")).status_code, 200)

    def test_upload_validation_and_protected_media_isolation(self):
        u1 = AuthUser.objects.create_user(username="f1@ex.com", email="f1@ex.com", password="StrongPassword#2026")
        f1 = FarmerProfile.objects.create(
            user=u1,
            full_name="Farmer One",
            phone="9111111111",
            district="Nadia",
            verification_status=FarmerProfile.STATUS_APPROVED,
        )
        u2 = AuthUser.objects.create_user(username="f2@ex.com", email="f2@ex.com", password="StrongPassword#2026")
        FarmerProfile.objects.create(
            user=u2,
            full_name="Farmer Two",
            phone="9222222222",
            district="Nadia",
            verification_status=FarmerProfile.STATUS_APPROVED,
        )

        self.client.force_login(u1)
        # Reject invalid image file
        bad_file = SimpleUploadedFile("bad.txt", b"not an image", content_type="text/plain")
        bad_resp = self.client.post(reverse("api_diagnose"), {"image": bad_file, "crop": "Rice"})
        self.assertEqual(bad_resp.status_code, 400)

        # Valid image when ML runtime unavailable returns 503 honestly and records upload
        with patch("farmerapp.ml_service._load_inception_model", return_value=(None, {}, "Prediction service unavailable: test mode")):
            diag_resp = self.client.post(
                reverse("api_diagnose"),
                {"image": make_test_image("leaf1.png"), "crop": "Rice"},
            )
            self.assertEqual(diag_resp.status_code, 503)
            self.assertFalse(diag_resp.json()["available"])

        pred = CropPrediction.objects.get(farmer_profile=f1)
        media_url = pred.uploaded_image.url

        # Owner can view their own uploaded image
        self.assertEqual(self.client.get(media_url).status_code, 200)

        # Another farmer cannot view Farmer One's crop prediction image
        self.client.force_login(u2)
        self.assertEqual(self.client.get(media_url).status_code, 403)

        # Unauthenticated user cannot view protected media
        self.client.logout()
        self.assertEqual(self.client.get(media_url).status_code, 403)

    def test_ai_mentor_endpoint_returns_knowledge_base_guidance(self):
        resp = self.client.post(
            reverse("api_mentor"),
            data='{"message": "brown spot on rice", "language": "en"}',
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("Brown spot", data["reply"])
        self.assertEqual(data["source"], "knowledge_base")

    def test_header_buttons_and_auto_logout_on_server_restart(self):
        guest_home = self.client.get("/")
        self.assertContains(guest_home, "Admin Login")
        self.assertContains(guest_home, reverse("adminportal:login"))

        u = AuthUser.objects.create_user(
            username="boot@ex.com",
            email="boot@ex.com",
            password="StrongPassword#2026",
        )
        FarmerProfile.objects.create(
            user=u,
            full_name="Boot Test Farmer",
            phone="9888888888",
            district="Hooghly",
            verification_status=FarmerProfile.STATUS_APPROVED,
        )
        login_resp = self.client.post(
            reverse("login"),
            {"email": "boot@ex.com", "password": "StrongPassword#2026"},
        )
        self.assertEqual(login_resp.status_code, 302)

        authed_home = self.client.get("/")
        self.assertContains(authed_home, "Logout")
        self.assertEqual(self.client.get(reverse("profile")).status_code, 200)

        # Simulate server stop & restart (new SERVER_BOOT_ID)
        with self.settings(SERVER_BOOT_ID="new-server-boot-id"):
            after_restart = self.client.get(reverse("profile"))
            self.assertEqual(after_restart.status_code, 302)
            self.assertFalse(after_restart.wsgi_request.user.is_authenticated)

    def test_prediction_cache_and_optional_mock_mode(self):
        import tempfile
        from pathlib import Path
        from django.test import override_settings
        from farmerapp.ml_service import (
            MOCK_MODEL_VERSION,
            get_inference_status,
            predict_crop_disease,
            reload_model_cache,
        )

        reload_model_cache()
        with tempfile.TemporaryDirectory() as tmpdir:
            img_path = Path(tmpdir) / "leaf.png"
            Image.new("RGB", (64, 64), color=(50, 160, 60)).save(img_path, format="PNG")

            with override_settings(MOCK_ML_INFERENCE=True):
                status = get_inference_status()
                self.assertTrue(status["inference_ready"])
                self.assertTrue(status["mock_mode"])
                self.assertEqual(status["model_version"], MOCK_MODEL_VERSION)

                with patch("farmerapp.ml_service._load_inception_model") as loader_mock:
                    first = predict_crop_disease(str(img_path), crop_hint="Tomato")
                    second = predict_crop_disease(str(img_path), crop_hint="Tomato")
                    loader_mock.assert_not_called()

                self.assertTrue(first.available)
                self.assertTrue(first.is_mock)
                self.assertFalse(first.cached)
                self.assertTrue(second.cached)
                self.assertEqual(first.predicted_disease, second.predicted_disease)
                self.assertEqual(first.confidence, second.confidence)

                reload_model_cache()
                third = predict_crop_disease(str(img_path), crop_hint="Tomato")
                self.assertFalse(third.cached)

        reload_model_cache()

    def test_ai_mentor_multilingual_history_and_community_dm_room(self):
        # Guest homepage sets CSRF cookie so POST /api/mentor/ works without login
        home_resp = self.client.get("/")
        self.assertIn("csrftoken", home_resp.cookies)

        # "Which scheme can help me?" must NOT trigger the "hi" substring greeting bug
        scheme_resp = self.client.post(
            reverse("api_mentor"),
            data='{"message": "Which scheme can help me?", "language": "hi"}',
            content_type="application/json",
        )
        self.assertEqual(scheme_resp.status_code, 200)
        self.assertIn("पीएम-किसान", scheme_resp.json()["reply"])

        # Guest AI mentor history is persisted in session and visible on GET /api/mentor/ and /chatbot/
        hist_resp = self.client.get(reverse("api_mentor"))
        self.assertEqual(hist_resp.status_code, 200)
        self.assertEqual(len(hist_resp.json()["history"]), 1)

        # Approved farmers can open and track DM rooms even before sending messages
        u1 = AuthUser.objects.create_user(username="c1@ex.com", email="c1@ex.com", password="StrongPassword#2026")
        f1 = FarmerProfile.objects.create(
            user=u1, full_name="Chat One", phone="9333333333", district="Nadia",
            verification_status=FarmerProfile.STATUS_APPROVED,
        )
        u2 = AuthUser.objects.create_user(username="c2@ex.com", email="c2@ex.com", password="StrongPassword#2026")
        f2 = FarmerProfile.objects.create(
            user=u2, full_name="Chat Two", phone="9444444444", district="Nadia",
            verification_status=FarmerProfile.STATUS_APPROVED,
        )
        self.client.force_login(u1)
        dm_resp = self.client.post(
            reverse("api_community"),
            data=f'{{"action": "start_dm", "farmer_code": "{f2.farmer_code}"}}',
            content_type="application/json",
        )
        self.assertEqual(dm_resp.status_code, 200)
        room_id = dm_resp.json()["room_id"]
        room_get = self.client.get(reverse("api_community") + f"?room={room_id}")
        self.assertEqual(room_get.status_code, 200)
        self.assertEqual(room_get.json()["current_room_title"], f2.full_name)
        self.assertTrue(any(r["room_id"] == room_id for r in room_get.json()["dm_rooms"]))

    def test_health_endpoint_open_redirect_guidance_and_market_guards(self):
        from farmerapp.views import _find_disease_guidance

        health_resp = self.client.get(reverse("api_health"))
        self.assertEqual(health_resp.status_code, 200)
        self.assertTrue(health_resp.json()["database"]["ok"])

        # Open redirect via //evil.com is rejected on farmerlogin
        u = AuthUser.objects.create_user(username="sec@ex.com", email="sec@ex.com", password="StrongPassword#2026")
        FarmerProfile.objects.create(
            user=u, full_name="Sec Farmer", phone="9555555555", district="Nadia",
            verification_status=FarmerProfile.STATUS_APPROVED,
        )
        login_resp = self.client.post(
            reverse("login") + "?next=//evil.com",
            {"email": "sec@ex.com", "password": "StrongPassword#2026"},
        )
        self.assertEqual(login_resp.status_code, 302)
        self.assertEqual(login_resp["Location"], "/")

        # Token-based disease guidance matching handles multi-word labels like Tomato Yellow Leaf Curl Virus
        tomato = Crop.objects.create(name="Tomato", slug="tomato", category="Vegetable", is_active=True)
        curl = Disease.objects.create(
            crop=tomato,
            code="leafcurl",
            name="Leaf curl virus",
            symptoms="Upward curling yellow leaves.",
            treatment_guidance="Install yellow sticky traps.",
            publication_status=Disease.STATUS_PUBLISHED,
        )
        self.assertEqual(_find_disease_guidance("Tomato — Tomato Yellow Leaf Curl Virus", tomato), curl)

        # Market API rejects NaN/Infinity and invalid DELETE ids cleanly with 400
        self.client.force_login(u)
        nan_resp = self.client.post(
            reverse("api_market"),
            data='{"item_name": "Wheat", "quantity": "NaN", "price": "100"}',
            content_type="application/json",
        )
        self.assertEqual(nan_resp.status_code, 400)
        del_resp = self.client.delete(reverse("api_market") + "?id=invalid")
        self.assertEqual(del_resp.status_code, 400)
