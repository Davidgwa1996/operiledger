from django.urls import path

from . import demo, invitations, members, personal, signup, views

urlpatterns = [
    path("auth/demo/preview", demo.preview),
    path("auth/demo/share", demo.share),
    path("auth/demo/join", demo.join),
    path("auth/owner-signup", signup.availability),
    path("auth/owner-signup/start", signup.start),
    path("auth/owner-signup/enroll", signup.enroll),
    path("auth/owner-signup/finish", signup.finish),
    path("auth/session", views.session),
    path("auth/account", personal.account),
    path("auth/login", views.sign_in),
    path("auth/logout", views.sign_out),
    path("auth/reauth", views.reauth),
    path("auth/recover", views.reset_password),
    path("auth/authenticator", views.replace_authenticator),
    path("auth/invitations", members.invite),
    path("auth/team-invitations", invitations.create),
    path("auth/team-invitations/list", invitations.list_pending),
    path("auth/team-invitations/<int:invite_id>/revoke", invitations.revoke),
    path("auth/invitation/preview", invitations.preview),
    path("auth/invitation/start", invitations.start),
    path("auth/invitation/accept", invitations.accept),
    path("auth/register", members.register),
    path("auth/members", members.directory),
    path("auth/members/<int:member_id>", members.update_member),
]
