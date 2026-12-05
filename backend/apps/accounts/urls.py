from django.urls import path

from . import members, signup, views

urlpatterns = [
    path("auth/owner-signup", signup.availability),
    path("auth/owner-signup/start", signup.start),
    path("auth/owner-signup/enroll", signup.enroll),
    path("auth/owner-signup/finish", signup.finish),
    path("auth/session", views.session),
    path("auth/login", views.sign_in),
    path("auth/logout", views.sign_out),
    path("auth/reauth", views.reauth),
    path("auth/recover", views.reset_password),
    path("auth/authenticator", views.replace_authenticator),
    path("auth/invitations", members.invite),
    path("auth/register", members.register),
    path("auth/members", members.directory),
    path("auth/members/<int:member_id>", members.update_member),
]
