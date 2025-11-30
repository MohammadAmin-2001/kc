from django.urls import path
from .views import LoginView, LogoutView, RefreshTokenView, CheckOTPView


urlpatterns = [
    path('glogin/', LoginView.as_view(), name='login'),
    path('glogout/', LogoutView.as_view(), name='logout'),
    path('refresh/', RefreshTokenView.as_view(), name='refresh'),
    path('check-otp/', CheckOTPView.as_view(), name='check-otp'),
]