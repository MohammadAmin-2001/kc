from django.urls import path
from .views import GrantLoginView, LogoutView,InfoView

urlpatterns = [
    path("glogin/", GrantLoginView.as_view(), name="glogin"),
    path("glogout/", LogoutView.as_view(), name="glogout"),
    path("get-group/", InfoView.as_view(), name="get-group"),
]


