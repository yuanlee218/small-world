from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from django.views.generic import TemplateView

from accounts import views as account_views
from accounts.forms import LoginForm
from accounts.signup_views import signup
from drops.views import weekly_drop
from experiment import views
from .ui import ui_preview
from accounts.questionnaire_views import questionnaire
from matching import views as matching_views
from matching.interaction_views import match_interact
from matching.chat import demo_chat
from .views import health

urlpatterns = [
    path("", TemplateView.as_view(template_name="home.html"), name="home"),
    path("health/", health, name="health"),
    path("signup/", signup, name="signup"),
    path("login", LoginView.as_view(authentication_form=LoginForm), name="login"),
    path("logout", LogoutView.as_view(), name="logout"),
    path("dashboard", account_views.dashboard, name="dashboard"),
    path("weekly-drop/", weekly_drop, name="weekly-drop"),
    path("dev/ui/", ui_preview, name="ui-preview"),
    path("questionnaire/", questionnaire, name="questionnaire"),
    path("dev/questionnaire/", questionnaire, {"preview": True}, name="questionnaire-preview"),
    path("matches/<slug:public_id>/chat/", demo_chat, name="demo-chat"),
    path("matches/<slug:public_id>/", match_interact, name="match-interact"),
    path("staff/drops/", matching_views.drops, name="staff-drops"),
    path("staff/drops/<str:drop_date>/", matching_views.drop_detail, name="staff-drop-detail"),
    path("<slug:team_hash>", views.experiment, name="experiment"),
    path("<slug:team_hash>/stats", views.stats, name="experiment-stats"),
]
