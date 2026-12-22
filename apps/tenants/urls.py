from django.urls import path

from apps.tenants import outlet_reports, outlets, views

app_name = "tenants"

urlpatterns = [
    path("outlets/", outlets.outlet_list, name="outlets"),
    path(
        "outlets/<uuid:outlet_id>/report/",
        outlet_reports.outlet_report,
        name="outlet_report",
    ),
    path("outlets/new/", outlets.outlet_edit, name="outlet_create"),
    path("outlets/<uuid:outlet_id>/edit/", outlets.outlet_edit, name="outlet_edit"),
    path("create/", views.create_tenant, name="create"),
    path("switch/", views.switch_tenant, name="switch"),
    path("team/", views.team, name="team"),
    path("invitations/<uuid:invitation_id>/revoke/", views.revoke, name="revoke"),
    path("invitations/accept/<str:token>/", views.accept, name="accept_invitation"),
]
