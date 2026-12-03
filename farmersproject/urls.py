from django.contrib import admin
from django.urls import include, path

from adminportal import views as adminviews
from farmerapp import views as farmerviews
from govtapp import views as govtviews

urlpatterns = [
    path("admin/", admin.site.urls),

    # Farmer & public routes (CropSathi AI + backwards-compatible aliases)
    path("", farmerviews.index, name="index"),
    path("register/", farmerviews.farmerregister, name="register"),
    path("farmer-register/", farmerviews.farmerregister, name="farmerregister"),
    path("login/", farmerviews.farmerlogin, name="login"),
    path("farmer-login/", farmerviews.farmerlogin, name="farmerlogin"),
    path("logout/", farmerviews.user_logout, name="log_out"),
    path("profile/", farmerviews.profile, name="profile"),
    path("detect-disease/", farmerviews.cropdisease, name="detect_disease"),
    path("crop-disease-detection/", farmerviews.cropdisease, name="cropdisease"),
    path("my-predictions/", farmerviews.dashboard, name="my_predictions"),
    path("farmer-dashboard/", farmerviews.dashboard, name="dashboard"),
    path("resources/", farmerviews.resources, name="resources"),
    path("about/", farmerviews.about, name="about"),
    path("contact/", farmerviews.contact, name="contact"),
    path("farmer-feedback/", farmerviews.feedback, name="farmer_feedback"),
    path("chatbot/", farmerviews.chatbot, name="chatbot"),

    # Protected farmer media
    path("media/<path:path>", farmerviews.protected_media, name="protected_media"),

    # Dedicated CropSathi Admin Portal
    path("admin-portal/", include("adminportal.urls")),

    # Public / Farmer APIs
    path("api/health/", farmerviews.api_health, name="api_health"),
    path("api/farmer/register/", farmerviews.api_farmer_register, name="api_farmer_register"),
    path("api/auth/login/", farmerviews.api_auth_login, name="api_auth_login"),
    path("api/auth/logout/", farmerviews.api_auth_logout, name="api_auth_logout"),
    path("api/diagnose/", farmerviews.api_diagnose, name="api_diagnose"),
    path("api/mentor/", farmerviews.api_mentor, name="api_mentor"),
    path("api/community/", farmerviews.api_community, name="api_community"),
    path("api/market/", farmerviews.api_market, name="api_market"),

    # Admin APIs
    path("api/admin/dashboard/summary/", adminviews.api_dashboard_summary, name="api_admin_summary"),
    path("api/admin/registrations/", adminviews.api_registrations_list, name="api_admin_registrations"),
    path("api/admin/registrations/<int:pk>/", adminviews.api_registration_detail, name="api_admin_registration_detail"),
    path("api/admin/registrations/<int:pk>/approve/", adminviews.api_approve_registration, name="api_admin_approve"),
    path("api/admin/registrations/<int:pk>/reject/", adminviews.api_reject_registration, name="api_admin_reject"),
    path("api/admin/farmers/", adminviews.api_farmers_list, name="api_admin_farmers"),
    path("api/admin/predictions/", adminviews.api_predictions_list, name="api_admin_predictions"),
    path("api/admin/crops/", adminviews.api_crops, name="api_admin_crops"),
    path("api/admin/diseases/", adminviews.api_diseases, name="api_admin_diseases"),
    path("api/admin/feedback/", adminviews.api_feedback, name="api_admin_feedback"),
    path("api/admin/reports/", adminviews.api_reports, name="api_admin_reports"),

    # Legacy officer / login routes (secured & redirected to Admin Portal)
    path("admin-login/", farmerviews.adminlogin, name="adminlogin"),
    path("govt-officer-register/", farmerviews.admin_login, name="govtlogin"),
    path("agriculture-experts/", farmerviews.expertlogin, name="expertlogin"),
    path("govt-officer", govtviews.index, name="govt_dashboard"),
    path("all-users/", govtviews.all_users, name="all_users"),
    path("pending-users/", govtviews.pending_users, name="pending_users"),
    path("feedback/", govtviews.feedback, name="feedback"),
    path("sentiment/", govtviews.sentiment, name="sentiment"),
    path("govt-graph/", govtviews.graph, name="govt_graph"),
    path("accept-user/<int:user_id>/", govtviews.accept_user, name="accept_user"),
    path("reject-user/<int:user_id>/", govtviews.reject_user, name="reject_user"),
    path("delete-user/<int:user_id>/", govtviews.delete_user, name="delete_user"),
]
