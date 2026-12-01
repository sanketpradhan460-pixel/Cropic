from django.shortcuts import redirect

from adminportal.roles import ROLE_SUPER_ADMIN, ROLE_VERIFICATION_ADMIN, admin_role_required


@admin_role_required()
def index(request):
    return redirect("adminportal:dashboard")


@admin_role_required()
def graph(request):
    return redirect("adminportal:reports")


@admin_role_required()
def feedback(request):
    return redirect("adminportal:feedback")


@admin_role_required()
def sentiment(request):
    return redirect("adminportal:feedback")


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_VERIFICATION_ADMIN)
def pending_users(request):
    return redirect("adminportal:registrations")


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_VERIFICATION_ADMIN)
def all_users(request):
    return redirect("adminportal:farmers")


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_VERIFICATION_ADMIN)
def accept_user(request, user_id: int):
    return redirect("adminportal:registrations")


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_VERIFICATION_ADMIN)
def reject_user(request, user_id: int):
    return redirect("adminportal:registrations")


@admin_role_required(ROLE_SUPER_ADMIN, ROLE_VERIFICATION_ADMIN)
def delete_user(request, user_id: int):
    return redirect("adminportal:farmers")
