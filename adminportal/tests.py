from django.contrib import admin as django_admin
from django.contrib.auth.models import User as AuthUser
from django.test import RequestFactory, TestCase
from django.urls import reverse

from adminportal.models import AuditLog
from adminportal.roles import (
    ROLE_ANALYST,
    ROLE_CONTENT_ADMIN,
    ROLE_SUPER_ADMIN,
    ROLE_VERIFICATION_ADMIN,
    ensure_admin_roles,
    get_user_admin_roles,
    user_has_admin_role,
)
from farmerapp.models import Crop, Disease, FarmerProfile, Feedback


class AdminPortalSecurityAndWorkflowTests(TestCase):
    def setUp(self):
        self.roles = ensure_admin_roles()

        self.super_admin = AuthUser.objects.create_user(
            username="superadmin", email="super@cropsathi.in", password="SuperPassword#2026", is_staff=True
        )
        self.super_admin.groups.add(self.roles[ROLE_SUPER_ADMIN])

        self.verifier = AuthUser.objects.create_user(
            username="verifier", email="ver@cropsathi.in", password="VerPassword#2026", is_staff=True
        )
        self.verifier.groups.add(self.roles[ROLE_VERIFICATION_ADMIN])

        self.analyst = AuthUser.objects.create_user(
            username="analyst", email="ana@cropsathi.in", password="AnaPassword#2026", is_staff=True
        )
        self.analyst.groups.add(self.roles[ROLE_ANALYST])

        self.content_admin = AuthUser.objects.create_user(
            username="content", email="con@cropsathi.in", password="ConPassword#2026", is_staff=True
        )
        self.content_admin.groups.add(self.roles[ROLE_CONTENT_ADMIN])

        self.farmer_user = AuthUser.objects.create_user(
            username="farmer@ex.com", email="farmer@ex.com", password="FarmerPassword#2026"
        )
        self.pending_farmer = FarmerProfile.objects.create(
            user=self.farmer_user,
            full_name="Sita Devi",
            phone="9876501234",
            district="Bankura",
            primary_crop="potato",
            verification_status=FarmerProfile.STATUS_PENDING,
        )

    def test_unauthenticated_and_farmer_blocked_from_admin_portal(self):
        self.assertEqual(self.client.get(reverse("adminportal:dashboard")).status_code, 302)
        self.assertEqual(self.client.get(reverse("api_admin_summary")).status_code, 401)
        self.assertEqual(
            self.client.post(reverse("adminportal:approve_registration", args=[self.pending_farmer.pk])).status_code,
            302,
        )

        # Approved farmer cannot access admin portal or admin APIs
        self.pending_farmer.verification_status = FarmerProfile.STATUS_APPROVED
        self.pending_farmer.save()
        self.client.force_login(self.farmer_user)
        self.assertEqual(self.client.get(reverse("adminportal:dashboard")).status_code, 403)
        self.assertEqual(self.client.get(reverse("api_admin_summary")).status_code, 403)
        self.assertEqual(
            self.client.post(reverse("api_admin_approve", args=[self.pending_farmer.pk])).status_code,
            403,
        )

    def test_role_based_access_control(self):
        # Analyst can view dashboard and reports, but CANNOT approve registrations or edit crops
        self.client.force_login(self.analyst)
        self.assertEqual(self.client.get(reverse("adminportal:dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("adminportal:reports")).status_code, 200)
        self.assertEqual(self.client.get(reverse("adminportal:registrations")).status_code, 403)
        self.assertEqual(
            self.client.post(reverse("adminportal:approve_registration", args=[self.pending_farmer.pk])).status_code,
            403,
        )
        self.assertEqual(self.client.get(reverse("adminportal:crops")).status_code, 403)

        # Content Admin can manage crops/diseases, CANNOT approve registrations
        self.client.force_login(self.content_admin)
        self.assertEqual(self.client.get(reverse("adminportal:crops")).status_code, 200)
        self.assertEqual(self.client.get(reverse("adminportal:diseases")).status_code, 200)
        self.assertEqual(self.client.get(reverse("adminportal:registrations")).status_code, 403)

    def test_rejection_requires_reason_and_prevents_duplicate_review(self):
        self.client.force_login(self.verifier)

        # Reject without reason -> 400 on API
        empty_rej = self.client.post(
            reverse("api_admin_reject", args=[self.pending_farmer.pk]),
            {"rejection_reason": ""},
        )
        self.assertEqual(empty_rej.status_code, 400)
        self.pending_farmer.refresh_from_db()
        self.assertEqual(self.pending_farmer.verification_status, FarmerProfile.STATUS_PENDING)

        # Reject with reason -> 200
        ok_rej = self.client.post(
            reverse("api_admin_reject", args=[self.pending_farmer.pk]),
            {"rejection_reason": "Incomplete district details"},
        )
        self.assertEqual(ok_rej.status_code, 200)
        self.pending_farmer.refresh_from_db()
        self.assertEqual(self.pending_farmer.verification_status, FarmerProfile.STATUS_REJECTED)
        self.assertEqual(self.pending_farmer.rejection_reason, "Incomplete district details")
        self.assertEqual(self.pending_farmer.reviewed_by, self.verifier)

        # Subsequent approve on already-rejected application returns 409 conflict
        dup_app = self.client.post(reverse("api_admin_approve", args=[self.pending_farmer.pk]))
        self.assertEqual(dup_app.status_code, 409)
        self.pending_farmer.refresh_from_db()
        self.assertEqual(self.pending_farmer.verification_status, FarmerProfile.STATUS_REJECTED)

    def test_suspend_reactivate_crop_disease_feedback_and_csv_export(self):
        self.pending_farmer.verification_status = FarmerProfile.STATUS_APPROVED
        self.pending_farmer.save()

        self.client.force_login(self.verifier)
        self.client.post(
            reverse("adminportal:suspend_farmer", args=[self.pending_farmer.pk]),
            {"suspension_reason": "Policy review"},
        )
        self.pending_farmer.refresh_from_db()
        self.assertEqual(self.pending_farmer.verification_status, FarmerProfile.STATUS_SUSPENDED)

        # Suspended farmer cannot log in
        self.client.logout()
        login_resp = self.client.post(
            reverse("login"),
            {"email": "farmer@ex.com", "password": "FarmerPassword#2026"},
        )
        self.assertContains(login_resp, "suspended")

        # Reactivate
        self.client.force_login(self.verifier)
        self.client.post(reverse("adminportal:reactivate_farmer", args=[self.pending_farmer.pk]))
        self.pending_farmer.refresh_from_db()
        self.assertEqual(self.pending_farmer.verification_status, FarmerProfile.STATUS_APPROVED)

        # Content Admin creates crop + disease + handles feedback
        self.client.force_login(self.content_admin)
        self.client.post(
            reverse("adminportal:crops"),
            {"name": "Mustard", "scientific_name": "Brassica juncea", "category": "Oilseed"},
        )
        crop = Crop.objects.get(name="Mustard")
        self.client.post(
            reverse("adminportal:diseases"),
            {
                "crop_id": crop.pk,
                "name": "Alternaria blight",
                "symptoms": "Dark concentric spots on leaves and pods.",
                "treatment_guidance": "Consult local KVK.",
                "publication_status": "published",
            },
        )
        self.assertTrue(Disease.objects.filter(crop=crop, name="Alternaria blight", publication_status="published").exists())

        fb = Feedback.objects.create(
            farmer_profile=self.pending_farmer,
            user_name=self.pending_farmer.full_name,
            user_email="farmer@ex.com",
            subject="Need help",
            rating=4,
            additional_comments="Please add mustard guides.",
        )
        self.client.post(
            reverse("adminportal:feedback"),
            {"feedback_id": fb.pk, "status": "resolved", "admin_notes": "Added Mustard KB."},
        )
        fb.refresh_from_db()
        self.assertEqual(fb.status, Feedback.STATUS_RESOLVED)
        self.assertEqual(fb.handled_by, self.content_admin)

        # Analyst exports registrations CSV
        self.client.force_login(self.analyst)
        csv_resp = self.client.get(reverse("adminportal:export_registrations"))
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn("text/csv", csv_resp["Content-Type"])
        self.assertIn(b"Sita Devi", csv_resp.content)
        self.assertTrue(AuditLog.objects.filter(action="registrations_exported").exists())

    def test_admin_api_validation_and_malformed_date_guards(self):
        self.client.force_login(self.content_admin)
        # Duplicate crop returns 409 instead of unhandled 500
        c1 = self.client.post(
            reverse("api_admin_crops"),
            data='{"name": "Wheat"}',
            content_type="application/json",
        )
        self.assertEqual(c1.status_code, 201)
        c2 = self.client.post(
            reverse("api_admin_crops"),
            data='{"name": "Wheat"}',
            content_type="application/json",
        )
        self.assertEqual(c2.status_code, 409)

        # Invalid crop_id or missing disease fields return 400 cleanly
        bad_dis = self.client.post(
            reverse("api_admin_diseases"),
            data='{"crop_id": "abc", "name": ""}',
            content_type="application/json",
        )
        self.assertEqual(bad_dis.status_code, 400)

        # Malformed date query params on reports/predictions do not raise 500
        self.client.force_login(self.analyst)
        rep_resp = self.client.get(reverse("adminportal:reports") + "?from=bad-date&to=2026-99-99")
        self.assertEqual(rep_resp.status_code, 200)
        pred_resp = self.client.get(reverse("adminportal:predictions") + "?from=invalid")
        self.assertEqual(pred_resp.status_code, 200)

    def test_super_admin_demotion_clears_superuser_and_protects_last_super_admin(self):
        second_super = AuthUser.objects.create_user(
            username="super2", email="super2@cropsathi.in", password="SuperPassword#2026", is_staff=True, is_superuser=True
        )
        second_super.groups.add(self.roles[ROLE_SUPER_ADMIN])

        self.client.force_login(self.super_admin)
        # Demote second_super -> Analyst
        resp = self.client.post(
            reverse("adminportal:settings"),
            {"form_type": "update_role", "user_id": second_super.pk, "role": ROLE_ANALYST},
        )
        self.assertEqual(resp.status_code, 302)
        second_super.refresh_from_db()
        self.assertFalse(second_super.is_superuser)
        self.assertEqual(get_user_admin_roles(second_super), [ROLE_ANALYST])
        self.assertFalse(user_has_admin_role(second_super, [ROLE_SUPER_ADMIN]))

        # Demoted account cannot create another admin -> expects 403
        self.client.force_login(second_super)
        resp_create = self.client.post(
            reverse("adminportal:settings"),
            {
                "form_type": "create_admin",
                "username": "rogue",
                "email": "rogue@cropsathi.in",
                "password": "StrongPassword#2026",
                "role": ROLE_SUPER_ADMIN,
            },
        )
        self.assertFalse(AuthUser.objects.filter(username="rogue").exists())
        self.assertEqual(resp_create.status_code, 403)

        # Last active Super Admin cannot demote themselves
        self.client.force_login(self.super_admin)
        self.client.post(
            reverse("adminportal:settings"),
            {"form_type": "update_role", "user_id": self.super_admin.pk, "role": ROLE_ANALYST},
        )
        self.super_admin.refresh_from_db()
        self.assertTrue(user_has_admin_role(self.super_admin, [ROLE_SUPER_ADMIN]))

        # Promote analyst to Super Admin sets is_superuser=True
        self.client.post(
            reverse("adminportal:settings"),
            {"form_type": "update_role", "user_id": self.analyst.pk, "role": ROLE_SUPER_ADMIN},
        )
        self.analyst.refresh_from_db()
        self.assertTrue(self.analyst.is_superuser)
        self.assertIn(ROLE_SUPER_ADMIN, get_user_admin_roles(self.analyst))

    def test_audit_log_is_read_only_in_admin_and_orm(self):
        entry = AuditLog.objects.create(
            actor=self.super_admin,
            actor_username=self.super_admin.username,
            action="test_event",
            entity_type="FarmerProfile",
            entity_id="1",
            summary="Created during unit test",
        )
        rf = RequestFactory()
        self.super_admin.is_superuser = True
        self.super_admin.save()
        req = rf.get("/admin/adminportal/auditlog/")
        req.user = self.super_admin

        model_admin = django_admin.site._registry[AuditLog]
        self.assertFalse(model_admin.has_add_permission(req))
        self.assertFalse(model_admin.has_change_permission(req, entry))
        self.assertFalse(model_admin.has_delete_permission(req, entry))
        self.assertNotIn("delete_selected", model_admin.get_actions(req))

        # Django Admin rejects add, change, and delete requests
        self.client.force_login(self.super_admin)
        self.assertEqual(self.client.get("/admin/adminportal/auditlog/add/").status_code, 403)
        self.assertEqual(self.client.post(f"/admin/adminportal/auditlog/{entry.pk}/delete/").status_code, 403)

        # ORM blocks modifying or deleting existing audit log records
        entry.summary = "Tampered summary"
        with self.assertRaises(PermissionError):
            entry.save()
        with self.assertRaises(PermissionError):
            entry.delete()
