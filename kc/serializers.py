from rest_framework import serializers



class LoginSerializer(serializers.Serializer):
    """Serializer for login request"""
    username = serializers.CharField(
        required=True,
        max_length=255,
        help_text="Username for authentication"
    )
    password = serializers.CharField(
        required=True,
        write_only=True,
        style={'input_type': 'password'},
        help_text="Password for authentication"
    )
    
    otp_code = serializers.CharField(
        required=False,
        write_only=True,
        help_text="Otp code for authentication",
    )

class LogoutSerializer(serializers.Serializer):
    """Serializer for logout request"""
    refresh_token = serializers.CharField(
        required=True,
        help_text="Refresh token to invalidate"
    )


class RefreshTokenSerializer(serializers.Serializer):
    """Serializer for token refresh request"""
    refresh_token = serializers.CharField(
        required=True,
        help_text="Refresh token to get new access token"
    )
    

class CheckOTPSerializer(serializers.Serializer):
    """Serializer for checking if user has OTP enabled"""
    username = serializers.CharField(
        required=True,
        max_length=255,
        help_text="Username to check for OTP status"
    )


class CheckOTPResponseSerializer(serializers.Serializer):
    """Serializer for OTP check response"""
    username = serializers.CharField()
    has_otp = serializers.BooleanField(
        help_text="Whether the user has OTP/2FA enabled"
    )
    