"""
API views for user authentication.
Handles login, logout, and token refresh operations.
"""
import logging
from rest_framework.views import APIView
from rest_framework import status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny

from .serializers import (
    LoginSerializer,
    LogoutSerializer,
    RefreshTokenSerializer,
    CheckOTPResponseSerializer,
    CheckOTPSerializer
    
)
from kc.authentication.services import UserAuthService
from kc.authentication.clients import KeycloakAuthClient
from kc.administrator.clients import KeycloakAdminClient
from .config import KeycloakConfig
from .exceptions import KeycloakAuthenticationError, KeycloakConnectionError

from functools import lru_cache

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def get_keycloak_client():
    """Get or create Keycloak client instance (singleton)"""
    config = KeycloakConfig()
    return KeycloakAuthClient(config)


@lru_cache(maxsize=1)
def get_keycloak_admin_client():
    """Get or create Keycloak admin client instance (singleton)"""
    config = KeycloakConfig()
    return KeycloakAdminClient(config)

class LoginView(APIView):
    """
    User login endpoint using Keycloak direct grant.
    
    POST /glogin/
    Body: {"username": "user", "password": "pass", otp_code:"12344"(optional)}
    Returns: Keycloak tokens (access_token, refresh_token, etc.)
    """
    permission_classes = [AllowAny]
    serializer_class = LoginSerializer
    
    def post(self, request):
        """Handle user login"""
        # Validate input
        serializer = self.serializer_class(data=request.data)
        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST
            )
        
   
        username = serializer.validated_data.get('username')
        password = serializer.validated_data.get('password')
        otp_code = serializer.validated_data.get('otp_code',None)
        
        keycloak = get_keycloak_client()
        try:
            # Attempt Keycloak login
            result = keycloak.direct_login(username=username, password=password,totp=otp_code)
            access_token = result.get("access_token")
            if not access_token:
                logger.error("Access token not received from Keycloak")
                return Response(
                    {"error": "Access token not received." , "detail": f"{result.get('error_description')}"},
                status=status.HTTP_401_UNAUTHORIZED
                )
                
        except KeycloakAuthenticationError as e:
            logger.error(f"Login failed for {username}: {str(e)}")
            return Response(
                {"error": "Invalid credentials."},
                status=status.HTTP_401_UNAUTHORIZED
            )
        except KeycloakConnectionError as e:
            logger.error(f"Keycloak connection error: {str(e)}")
            return Response(
                {"error": "Authentication service unavailable."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )
        except Exception as e:
            logger.exception(f"Unexpected error during login: {str(e)}")
            return Response(
                {"error": "An unexpected error occurred."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        # Fetch user info from Keycloak
        try:
            user_info = keycloak.get_user_info(access_token)
        except Exception as e:
            logger.exception(f"Error fetching user info: {str(e)}")
            return Response(
                {"error": "Failed to fetch user information."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        # Extract user identifiers
        keycloak_id = user_info.get("sub")
        kc_username = user_info.get("preferred_username")

        if not keycloak_id or not kc_username:
            logger.error("Incomplete user info from SSO")
            return Response(
                {"error": "Incomplete user info from SSO."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Get or create local user
        try:
            user = UserAuthService.get_or_create_user(
                keycloak_id=keycloak_id,
                username=kc_username
                )
            
            logger.info(f"User {username} logged in successfully")
            
        except Exception as e:
            logger.exception(f"Error creating/updating user: {str(e)}")
            return Response(
                {"error": "Failed to create or update user."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        return Response(result, status=status.HTTP_200_OK)


class LogoutView(APIView):
    """
    User logout endpoint.
    
    POST /glogout/
    Body: {"refresh_token": "..."}
    """
    permission_classes = [IsAuthenticated]
    serializer_class = LogoutSerializer

    def post(self, request):
        """Handle user logout"""
        # Validate input
        serializer = self.serializer_class(data=request.data)
        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST
            )
        
        refresh_token = serializer.validated_data['refresh_token']

        try:
            keycloak = get_keycloak_client()
            keycloak.logout(refresh_token=refresh_token)
            logger.info(f"User {request.user.username} logged out successfully")
            return Response(
                {"message": "Logged out successfully."},
                status=status.HTTP_200_OK
            )

        except KeycloakAuthenticationError as e:
            logger.error(f"Logout error: {str(e)}")
            return Response(
                {"error": "Failed to logout."},
                status=status.HTTP_400_BAD_REQUEST
            )

        except Exception as e:
            logger.exception(f"Logout failed: {str(e)}")
            return Response(
                {"error": "Logout failed."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class RefreshTokenView(APIView):
    """
    Refresh access token endpoint.
    
    POST /refresh/
    Body: {"refresh_token": "..."}
    Returns: New tokens
    """
    permission_classes = [AllowAny]
    serializer_class = RefreshTokenSerializer

    def post(self, request):
        """Handle token refresh"""
        # Validate input
        serializer = self.serializer_class(data=request.data)
        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST
            )
        
        refresh_token = serializer.validated_data['refresh_token']

        try:
            keycloak = get_keycloak_client()
            result = keycloak.refresh_token(refresh_token=refresh_token)
            logger.info("Access token renewed successfully")
            return Response(result, status=status.HTTP_200_OK)

        except KeycloakAuthenticationError as e:
            logger.warning(f"Token refresh failed: {str(e)}")
            return Response(
                {"error": "Token expired or invalid."},
                status=status.HTTP_401_UNAUTHORIZED
            )

        except Exception as e:
            logger.exception(f"Token refresh failed: {str(e)}")
            return Response(
                {"error": "Token refresh failed."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
            


class CheckOTPView(APIView):
    """
    Check if user has OTP/2FA enabled before login.
    
    POST /check-otp/
    Body: {"username": "user"}
    Returns: {"username": "user", "has_otp": true/false}
    """
    permission_classes = [AllowAny]
    serializer_class = CheckOTPSerializer
    
    def post(self, request):
        """Check if user has OTP enabled in Keycloak"""
        # Validate input
        serializer = self.serializer_class(data=request.data)
        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST
            )
        
        username = serializer.validated_data.get('username')
        has_otp = False
        
        try:
            # Get Keycloak admin client
            admin_client = get_keycloak_admin_client()
            
            # Get user ID from Keycloak by username
            user_id = admin_client.get_user_by_username(username, get_id=True)
            
            if user_id:
                # Check if user has OTP configured in Keycloak
                has_otp = admin_client.user_has_otp_configured(user_id)
                logger.info(f"OTP check for {username} (ID: {user_id}): has_otp={has_otp}")
                
            else:
                logger.warning(f"User {username} not found in Keycloak")
            
            response_data = {
                "username": username,
                "has_otp": has_otp
            }
            
            response_serializer = CheckOTPResponseSerializer(data=response_data)
            response_serializer.is_valid(raise_exception=True)
            
            return Response(
                response_serializer.validated_data,
                status=status.HTTP_200_OK
            )
            
        except Exception as e:
            logger.exception(f"Error checking OTP status for {username}: {str(e)}")
            return Response(
                {"error": "Failed to check OTP status."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
