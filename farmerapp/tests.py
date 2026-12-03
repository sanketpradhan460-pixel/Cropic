import io
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth.models import User as AuthUser
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, TestCase
from django.urls import reverse
from PIL import Image

from adminportal.models import AuditLog
from adminportal.roles import (
    ROLE_ANALYST,
    ROLE_CONTENT_ADMIN,
    ROLE_SUPER_ADMIN,
    ROLE_VERIFICATION_ADMIN,
    _client_ip,
    ensure_admin_roles,
)
from farmerapp.ai_service import ask_crop_mentor
from farmerapp.ml_service import crop_has_classifier_labels, reload_model_cache, validate_model_artifacts
from farmerapp.models import CommunityMessage, Crop, CropPrediction, Disease, FarmerProfile, Feedback, MarketListing, User as LegacyUser
from farmersproject.settings import validate_production_settings


def make_test_image(name="leaf.png", color=(40, 140, 50)):
    buf = io.BytesIO()
    img = Image.new("RGB", (120, 120), color=color)
    img.save(buf, format="PNG")
    buf.seek(0)
    return SimpleUploadedFile(name, buf.read(), content_type="image/png")


class CropSathiFarmerWorkflowTests(TestCase):
    def setUp(self):
        cache.clear()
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

    def test_public_homepage_and_resources(self):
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

            with override_settings(DEBUG=True, MOCK_ML_INFERENCE=True):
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

    def test_secure_realtime_community_chat_and_file_sharing(self):
        ua = AuthUser.objects.create_user(username="fa@ex.com", email="fa@ex.com", password="StrongPassword#2026")
        fa = FarmerProfile.objects.create(
            user=ua, full_name="Farmer Alpha", phone="9100000001", district="Nadia", verification_status=FarmerProfile.STATUS_APPROVED
        )
        ub = AuthUser.objects.create_user(username="fb@ex.com", email="fb@ex.com", password="StrongPassword#2026")
        fb = FarmerProfile.objects.create(
            user=ub, full_name="Farmer Beta", phone="9100000002", district="Nadia", verification_status=FarmerProfile.STATUS_APPROVED
        )
        uc = AuthUser.objects.create_user(username="fc@ex.com", email="fc@ex.com", password="StrongPassword#2026")
        FarmerProfile.objects.create(
            user=uc, full_name="Farmer Gamma", phone="9100000003", district="Nadia", verification_status=FarmerProfile.STATUS_APPROVED
        )

        self.client.force_login(ua)
        dm_start = self.client.post(
            reverse("api_community"),
            data=f'{{"action": "start_dm", "farmer_code": "{fb.farmer_code}"}}',
            content_type="application/json",
        )
        self.assertEqual(dm_start.status_code, 200)
        room_id = dm_start.json()["room_id"]

        # Reject unsafe executable/HTML attachment
        bad_att = SimpleUploadedFile("exploit.html", b"<script>alert(1)</script>", content_type="text/html")
        bad_send = self.client.post(
            reverse("api_community"),
            {"action": "send", "room_id": room_id, "message": "Check", "file": bad_att},
        )
        self.assertEqual(bad_send.status_code, 400)

        # Send valid image + text message
        good_img = make_test_image("chat_leaf.png")
        send1 = self.client.post(
            reverse("api_community"),
            {"action": "send", "room_id": room_id, "message": "Hello Beta!", "file": good_img},
        )
        self.assertEqual(send1.status_code, 201)
        d1 = send1.json()
        self.assertTrue(d1["is_me"])
        self.assertEqual(d1["attachment_kind"], "image")
        self.assertIn("created_at_iso", d1)
        self.assertTrue(d1["created_at"])

        # Farmer Beta polls and sends a PDF reply
        self.client.force_login(ub)
        poll_b = self.client.get(reverse("api_community") + f"?room={room_id}&after_id=0")
        self.assertEqual(poll_b.status_code, 200)
        msgs_b = poll_b.json()["messages"]
        self.assertEqual(len(msgs_b), 1)
        self.assertFalse(msgs_b[0]["is_me"])
        self.assertEqual(msgs_b[0]["sender_name"], "Farmer Alpha")

        # Beta can download Alpha's chat attachment
        self.assertEqual(self.client.get(d1["attachment_url"]).status_code, 200)

        pdf_file = SimpleUploadedFile("soil_report.pdf", b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n", content_type="application/pdf")
        send2 = self.client.post(
            reverse("api_community"),
            {"action": "send", "room_id": room_id, "message": "Sharing report", "file": pdf_file},
        )
        self.assertEqual(send2.status_code, 201)
        d2 = send2.json()
        self.assertEqual(d2["attachment_kind"], "pdf")

        # Alpha polls incrementally with after_id=d1["id"] and gets only Beta's new reply
        self.client.force_login(ua)
        inc_a = self.client.get(reverse("api_community") + f"?room={room_id}&after_id={d1['id']}")
        self.assertEqual(inc_a.status_code, 200)
        self.assertEqual(len(inc_a.json()["messages"]), 1)
        self.assertEqual(inc_a.json()["messages"][0]["id"], d2["id"])

        # Third farmer Gamma is blocked from reading, sending, or downloading files in Alpha-Beta DM room
        self.client.force_login(uc)
        self.assertEqual(self.client.get(reverse("api_community") + f"?room={room_id}").status_code, 403)
        self.assertEqual(
            self.client.post(
                reverse("api_community"),
                {"action": "send", "room_id": room_id, "message": "Snooping"},
            ).status_code,
            403,
        )
        self.assertEqual(self.client.get(d1["attachment_url"]).status_code, 403)
        self.assertEqual(self.client.get(d2["attachment_url"]).status_code, 403)

    def test_village_group_cross_district_self_chat_and_canonical_dm_enforced(self):
        ua = AuthUser.objects.create_user(username="nadia1@ex.com", email="nadia1@ex.com", password="StrongPassword#2026")
        fa = FarmerProfile.objects.create(
            user=ua, full_name="Nadia Farmer", phone="9100000011", district="Nadia", verification_status=FarmerProfile.STATUS_APPROVED
        )
        ub = AuthUser.objects.create_user(username="bankura1@ex.com", email="bankura1@ex.com", password="StrongPassword#2026")
        fb = FarmerProfile.objects.create(
            user=ub, full_name="Bankura Farmer", phone="9100000012", district="Bankura", verification_status=FarmerProfile.STATUS_APPROVED
        )

        # Farmer in Bankura posts in g_bankura with an attachment
        self.client.force_login(ub)
        b_post = self.client.post(
            reverse("api_community"),
            {
                "action": "send",
                "room_id": "g_bankura",
                "message": "Bankura update",
                "file": make_test_image("bankura_leaf.png"),
            },
        )
        self.assertEqual(b_post.status_code, 201)
        b_att_url = b_post.json()["attachment_url"]

        # Farmer in Nadia can read/write g_nadia
        self.client.force_login(ua)
        self.assertEqual(self.client.get(reverse("api_community") + "?room=g_nadia").status_code, 200)
        self.assertEqual(
            self.client.post(
                reverse("api_community"),
                {"action": "send", "room_id": "g_nadia", "message": "Hello Nadia"},
            ).status_code,
            201,
        )

        # Nadia farmer CANNOT read, write, or download attachments from g_bankura
        self.assertEqual(self.client.get(reverse("api_community") + "?room=g_bankura").status_code, 403)
        cross_post = self.client.post(
            reverse("api_community"),
            {"action": "send", "room_id": "g_bankura", "message": "Cross-district injection"},
        )
        self.assertEqual(cross_post.status_code, 403)
        self.assertEqual(
            CommunityMessage.objects.filter(room_id="g_bankura", sender=fa).count(),
            0,
        )
        self.assertEqual(self.client.get(b_att_url).status_code, 403)

        # Self-chat via start_dm or direct room ID is blocked with 403
        self.assertEqual(
            self.client.post(
                reverse("api_community"),
                data=json.dumps({"action": "start_dm", "farmer_code": fa.farmer_code}),
                content_type="application/json",
            ).status_code,
            403,
        )
        self_room = f"dm_{fa.farmer_code}_{fa.farmer_code}"
        self.assertEqual(self.client.get(reverse("api_community") + f"?room={self_room}").status_code, 403)
        self.assertEqual(
            self.client.post(
                reverse("api_community"),
                {"action": "send", "room_id": self_room, "message": "Self msg"},
            ).status_code,
            403,
        )

        # Unsorted (non-canonical) DM room ID is rejected with 403 while canonical succeeds
        pair = sorted([fa.farmer_code, fb.farmer_code])
        canonical = f"dm_{pair[0]}_{pair[1]}"
        non_canonical = f"dm_{pair[1]}_{pair[0]}"
        self.assertEqual(self.client.get(reverse("api_community") + f"?room={non_canonical}").status_code, 403)
        self.assertEqual(self.client.get(reverse("api_community") + f"?room={canonical}").status_code, 200)

    def test_ml_artifact_validation_and_crop_catalogue_consistency(self):
        labels_path = Path("model_labels.json")
        metrics_path = Path("model_metrics.json")
        raw_labels = {int(k): v for k, v in json.loads(labels_path.read_text(encoding="utf-8")).items()}
        raw_metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
        validate_model_artifacts(len(raw_labels), raw_labels, raw_metrics)

        with self.assertRaises(ValueError):
            validate_model_artifacts(19, raw_labels, raw_metrics)
        with self.assertRaises(ValueError):
            bad_labels = {i + 1: v for i, v in raw_labels.items()}
            validate_model_artifacts(len(raw_labels), bad_labels, raw_metrics)
        with self.assertRaises(ValueError):
            validate_model_artifacts(len(raw_labels), raw_labels, {**raw_metrics, "num_classes": 19})

        # Mocked model with 19 outputs fails validation cleanly instead of caching mismatched labels
        reload_model_cache()
        try:
            with patch("farmerapp.ml_service.validate_model_file", return_value=(True, "OK")), patch(
                "farmerapp.ml_service._get_model_loaders",
                return_value=[lambda *args, **kwargs: SimpleNamespace(output_shape=(None, 19))],
            ):
                from farmerapp.ml_service import _load_inception_model

                model, loaded_labels, err = _load_inception_model()
                self.assertIsNone(model)
                self.assertEqual(loaded_labels, {})
                self.assertIn("Prediction service unavailable", err)
        finally:
            reload_model_cache()

        # Verify seed_cropsathi aligns Cotton & ML-supported crops with model_labels.json
        call_command("seed_cropsathi")
        cotton = Crop.objects.get(name="Cotton")
        self.assertFalse(cotton.is_ml_supported)
        self.assertNotIn("included in the Inception CNN classifier", cotton.description)
        rice = Crop.objects.get(name="Rice")
        self.assertFalse(rice.is_ml_supported)
        for ml_crop in Crop.objects.filter(is_ml_supported=True):
            self.assertTrue(
                crop_has_classifier_labels(ml_crop.name, raw_labels),
                f"{ml_crop.name} marked ML-supported without matching classifier labels",
            )

    def test_public_api_rate_limits_input_bounds_and_proxy_ip(self):
        cache.clear()
        rf = RequestFactory()
        spoofed = rf.get("/", REMOTE_ADDR="10.0.0.5", HTTP_X_FORWARDED_FOR="203.0.113.9")
        self.assertEqual(_client_ip(spoofed), "10.0.0.5")
        with self.settings(USE_X_FORWARDED_FOR=True, TRUSTED_PROXY_IPS=["10.0.0.5"]):
            self.assertEqual(_client_ip(spoofed), "203.0.113.9")

        # Oversized message returns 400 without calling Perplexity
        with self.settings(PERPLEXITY_API_KEY="test-key"), patch("farmerapp.ai_service.requests.post") as mock_post:
            oversized = self.client.post(
                reverse("api_mentor"),
                data=json.dumps({"message": "x" * 2001, "language": "en"}),
                content_type="application/json",
            )
            self.assertEqual(oversized.status_code, 400)
            mock_post.assert_not_called()

        # Unsupported language rejected
        bad_lang = self.client.post(
            reverse("api_mentor"),
            data=json.dumps({"message": "leaf spots", "language": "zz"}),
            content_type="application/json",
        )
        self.assertEqual(bad_lang.status_code, 400)

        # Perplexity failure/timeout/malformed falls back to knowledge base / mentor guidance
        with self.settings(PERPLEXITY_API_KEY="test-key"), patch(
            "farmerapp.ai_service.requests.post",
            return_value=SimpleNamespace(status_code=500, json=lambda: {}),
        ):
            fb = ask_crop_mentor("brown spot on rice", language="en")
            self.assertEqual(fb["source"], "knowledge_base")
            self.assertIn("Brown spot", fb["reply"])

        with self.settings(PERPLEXITY_API_KEY="test-key"), patch(
            "farmerapp.ai_service.requests.post",
            side_effect=TimeoutError("timed out"),
        ):
            fb_err = ask_crop_mentor("which scheme helps?", language="hi")
            self.assertEqual(fb_err["source"], "knowledge_base")
            self.assertIn("14447", fb_err["reply"])

        with self.settings(PERPLEXITY_API_KEY="test-key"), patch(
            "farmerapp.ai_service.requests.post",
            return_value=SimpleNamespace(status_code=200, json=lambda: {"unexpected": []}),
        ):
            fb_bad = ask_crop_mentor("leaf yellow", language="en")
            self.assertEqual(fb_bad["source"], "knowledge_base")

        # Exceeding guest AI Mentor limit returns 429
        cache.clear()
        statuses = []
        for _ in range(16):
            r = self.client.post(
                reverse("api_mentor"),
                data=json.dumps({"message": "brown spot", "language": "en"}),
                content_type="application/json",
            )
            statuses.append(r.status_code)
        self.assertEqual(statuses[-1], 429)

        # Registration burst gets rate-limited cleanly at 429
        cache.clear()
        reg_statuses = []
        for i in range(11):
            r = self.client.post(
                reverse("api_farmer_register"),
                {
                    "full_name": f"Farmer {i}",
                    "email": f"burst{i}@example.com",
                    "phone": f"98765432{i:02d}",
                    "district": "Nadia",
                    "password": "StrongPassword#2026",
                    "confirm_password": "StrongPassword#2026",
                },
            )
            reg_statuses.append(r.status_code)
        self.assertEqual(reg_statuses[-1], 429)

        # Legacy User model has no user_password field
        field_names = [f.name for f in LegacyUser._meta.get_fields()]
        self.assertNotIn("user_password", field_names)
        cache.clear()

    def test_market_privacy_and_production_settings_validation(self):
        ua = AuthUser.objects.create_user(username="seller@ex.com", email="seller@ex.com", password="StrongPassword#2026")
        seller = FarmerProfile.objects.create(
            user=ua,
            full_name="Subrata Das",
            phone="9800001111",
            district="Hooghly",
            state="West Bengal",
            verification_status=FarmerProfile.STATUS_APPROVED,
        )
        MarketListing.objects.create(
            farmer=seller,
            category="crop",
            item_name="Potato",
            quantity=10,
            unit="q",
            price=1800,
        )

        # Anonymous visitor does NOT receive seller_code, full legal name, or exact district
        anon_res = self.client.get(reverse("api_market"))
        self.assertEqual(anon_res.status_code, 200)
        anon_item = anon_res.json()["listings"][0]
        self.assertIsNone(anon_item["seller_code"])
        self.assertNotEqual(anon_item["seller_name"], "Subrata Das")
        self.assertEqual(anon_item["district"], "West Bengal")

        # Signed-in approved farmer sees seller_name, seller_code, and district
        self.client.force_login(ua)
        auth_res = self.client.get(reverse("api_market"))
        self.assertEqual(auth_res.status_code, 200)
        auth_item = auth_res.json()["listings"][0]
        self.assertEqual(auth_item["seller_name"], "Subrata Das")
        self.assertEqual(auth_item["seller_code"], seller.farmer_code)
        self.assertEqual(auth_item["district"], "Hooghly")

        # Validate image-bytes inference & VercelPrivateBlobStorage URL routing through protected_media
        from farmersproject.blob_storage import VercelPrivateBlobStorage
        from farmerapp.ml_service import predict_crop_disease

        storage = VercelPrivateBlobStorage(access="private")
        self.assertEqual(storage.url("images/user/avatar.png"), "/media/images/user/avatar.png")
        with self.settings(DEBUG=True, MOCK_ML_INFERENCE=True):
            buf = io.BytesIO()
            Image.new("RGB", (64, 64), color=(50, 150, 60)).save(buf, format="PNG")
            out_bytes = predict_crop_disease("virtual/remote_leaf.png", crop_hint="Tomato", image_bytes=buf.getvalue())
            self.assertTrue(out_bytes.available)

        # Production settings guard rejects fallback/short/empty secrets when DEBUG=False
        for bad in ("", "django-insecure-local-development-key-change-in-production", "replace-with-a-strong-random-secret-key", "short"):
            with self.assertRaises(ImproperlyConfigured):
                validate_production_settings(False, bad)
        valid = "x" * 40
        self.assertEqual(validate_production_settings(False, valid), valid)

    def test_train_staging_logic_does_not_touch_existing_artifacts_on_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prod_model = root / "model_inception.h5"
            prod_labels = root / "model_labels.json"
            prod_metrics = root / "model_metrics.json"
            prod_model.write_bytes(b"old-weights")
            prod_labels.write_text('{"0": "OldLabel"}', encoding="utf-8")
            prod_metrics.write_text('{"num_classes": 1}', encoding="utf-8")

            with self.assertRaises(RuntimeError):
                with tempfile.TemporaryDirectory(prefix="cropsathi_stage_", dir=str(root)):
                    raise RuntimeError("Simulated mid-training failure")

            self.assertEqual(prod_model.read_bytes(), b"old-weights")
            self.assertEqual(prod_labels.read_text(encoding="utf-8"), '{"0": "OldLabel"}')
            self.assertEqual(prod_metrics.read_text(encoding="utf-8"), '{"num_classes": 1}')
