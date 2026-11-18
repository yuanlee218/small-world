from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from django.views.generic import TemplateView

from drops.views import weekly_drop
from experiment import views

urlpatterns = [
    path("", TemplateView.as_view(template_name="home.html"), name="home"),
    path("login", LoginView.as_view(), name="login"),
    path("logout", LogoutView.as_view(), name="logout"),
    path("dashboard", login_required(TemplateView.as_view(template_name="dashboard.html")), name="dashboard"),
    path("weekly-drop/", weekly_drop, name="weekly-drop"),
    path("<slug:team_hash>", views.experiment, name="experiment"),
    path("<slug:team_hash>/stats", views.stats, name="experiment-stats"),
]
