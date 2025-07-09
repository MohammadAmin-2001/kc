from django.urls import path
from . import views

urlpatterns = [
    path("glogin/", views.grant_login, name="glogin"),
    path("logout/", views.logout, name="logout"),
]


