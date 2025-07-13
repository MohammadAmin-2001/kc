from django.urls import path
from .views import GrantLoginView, LogoutView

urlpatterns = [
    path("glogin/", GrantLoginView.as_view(), name="glogin"),
    path("glogout/", LogoutView.as_view(), name="glogout"),
]


