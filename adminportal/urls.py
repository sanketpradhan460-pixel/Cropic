from django.urls import path

from adminportal import views

app_name = "adminportal"

urlpatterns = [
    path("login/", views.admin_login_view, name="login"),
    path("logout/", views.admin_logout_view, name="logout"),
    path("", views.dashboard_view, name="dashboard"),
    path("registrations/", views.registrations_view, name="registrations"),
    path("registrations/<int:pk>/", views.registration_detail_view, name="registration_detail"),
    path("registrations/<int:pk>/approve/", views.approve_registration_view, name="approve_registration"),
    path("registrations/<int:pk>/reject/", views.reject_registration_view, name="reject_registration"),
    path("farmers/", views.farmers_view, name="farmers"),
    path("farmers/<int:pk>/", views.farmer_detail_view, name="farmer_detail"),
    path("farmers/<int:pk>/suspend/", views.suspend_farmer_view, name="suspend_farmer"),
    path("farmers/<int:pk>/reactivate/", views.reactivate_farmer_view, name="reactivate_farmer"),
    path("predictions/", views.predictions_view, name="predictions"),
    path("predictions/export/", views.export_predictions_csv, name="export_predictions"),
    path("crops/", views.crops_view, name="crops"),
    path("diseases/", views.diseases_view, name="diseases"),
    path("feedback/", views.feedback_view, name="feedback"),
    path("reports/", views.reports_view, name="reports"),
    path("reports/export-registrations/", views.export_registrations_csv, name="export_registrations"),
    path("activity/", views.activity_view, name="activity"),
    path("settings/", views.settings_view, name="settings"),
]
