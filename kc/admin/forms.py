from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth import authenticate

class AdminAuthenticationWithOTPForm(AuthenticationForm):
    otp_code = forms.CharField(
        required=False,
        label="OTP Code",
        help_text="Optional (Only if you activated OTP for your account.)",
        widget=forms.TextInput(attrs={"autocomplete": "one-time-code"})
    )
