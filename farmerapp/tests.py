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
