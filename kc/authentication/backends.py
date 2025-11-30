from django.contrib.auth.backends import BaseBackend
from django.utils.translation import gettext_lazy as _
from django.contrib.auth import get_user_model
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from typing import Optional, Tuple
import logging

from .clients import KeycloakAuthClient
from .services import UserAuthService
from ..config import KeycloakConfig
from ..exceptions import KeycloakAuthenticationError, KeycloakConnectionError

logger = logging.getLogger(__name__)

# Initialize Keycloak client
_keycloak_client = None


def get_keycloak_client():
    """Lazy initialization of Keycloak client"""
    global _keycloak_client
    if _keycloak_client is None:
        _keycloak_client = KeycloakAuthClient(KeycloakConfig())
    return _keycloak_client


class KeycloakBearerAuthentication(BaseAuthentication):
    """
    DRF authentication class that validates Keycloak access tokens.
    
    Usage in views:
        authentication_classes = [KeycloakBearerAuthentication]
    
    Usage in settings.py:
        REST_FRAMEWORK = {
            'DEFAULT_AUTHENTICATION_CLASSES': [
                'kc.authentication.backends.KeycloakBearerAuthentication',
            ]
        }
    
    Header format:
        Authorization: Bearer <access_token>
    """
    keyword = 'Bearer'
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.keycloak = get_keycloak_client()
    
    def authenticate(self, request) -> Optional[Tuple]:
        """
        Authenticate the request and return a two-tuple of (user, token).
        
        Args:
            request: Django request object
            
        Returns:
            Tuple of (user, token) or None if authentication is not attempted
            
        Raises:
            AuthenticationFailed: If authentication fails
        """
        auth_header = self.get_authorization_header(request)
        
        if not auth_header:
            return None
        
        try:
            auth = auth_header.split()
        except AttributeError:
            return None
        
        # Check for Bearer keyword
        if not auth or auth[0].lower() != self.keyword.lower():
            return None
        
        # Validate header format
        if len(auth) == 1:
            msg = _('Invalid token header. No credentials provided.')
            raise AuthenticationFailed(msg)
        elif len(auth) > 2:
            msg = _('Invalid token header. ')
            raise AuthenticationFailed(msg)
        
        token = auth[1]
        
        # Validate token and get user
        return self.authenticate_credentials(token)
    
    def authenticate_credentials(self, token: str) -> Tuple:
        """
        Validate the token and return user.
        
        Args:
            token: Access token string
            
        Returns:
            Tuple of (user, token)
            
        Raises:
            AuthenticationFailed: If token is invalid or user creation fails
        """
        try:
            # Fetch user info from Keycloak
            user_info = self.keycloak.get_user_info(token)
            
        except KeycloakAuthenticationError as e:
            logger.error(f"Token validation failed: {str(e)}")
            raise AuthenticationFailed(_("Invalid or expired token."))
        except KeycloakConnectionError as e:
            logger.error(f"Keycloak connection error: {str(e)}")
            raise AuthenticationFailed(_("Authentication service unavailable."))
        except Exception as e:
            logger.exception(f"Unexpected error validating token: {str(e)}")
            raise AuthenticationFailed(_("Token validation error."))

        # Extract user identifiers
        username = user_info.get("preferred_username")
        keycloak_id = user_info.get("sub")
        
        if not username or not keycloak_id:
            logger.error("Incomplete user info from Keycloak")
            raise AuthenticationFailed(_("Incomplete user info from SSO."))
        
        # Get or create user
        try:
            user = UserAuthService.get_or_create_user(
                keycloak_id=keycloak_id,
                username=username
            )
            
            logger.debug(f"Authenticated user: {username}")
            return (user, token)
            
        except Exception as e:
            logger.exception(f"Error creating/retrieving user: {str(e)}")
            raise AuthenticationFailed(_("Failed to authenticate user."))
    
    def get_authorization_header(self, request) -> Optional[str]:
        """
        Extract the Authorization header from the request.
        
        Args:
            request: Django request object
            
        Returns:
            Authorization header string or None
        """
        return request.headers.get("Authorization", None)
    

class KeycloakAdminBackend(BaseBackend):
    """
    settings.py
    Django authentication backend class for authentication admin panel 
    
    AUTHENTICATION_BACKENDS = [
    'kc.authentication.backends.KeycloakAdminBackend',
    'django.contrib.auth.backends.ModelBackend',
]
    """
    def authenticate(self, request, username=None, password=None, **kwargs):
        if not username or not password:
            return None

        try:
            kc = KeycloakAuthClient()
        except Exception as e:
            logger.exception("Failed to create KeycloakAuthClient: %s", e)
            return None

        try:
            tokens = kc.direct_login(username=username, password=password)
        except Exception as exc:
            logger.warning("Keycloak direct_login failed for %s: %s", username, exc)
            return None

        access_token = tokens.get("access_token")
        if not access_token:
            logger.warning("No access_token returned from Keycloak for %s", username)
            return None

        try:
            user_info = kc.get_user_info(access_token)
        except Exception as exc:
            logger.exception("Failed to fetch user info from Keycloak: %s", exc)
            return None

        groups = user_info.get("groups", [])
        if not isinstance(groups, (list, tuple)):
            groups = []

        if "admin" not in groups:
            logger.info("User %s is not in 'admin' group: %s", username, groups)
            return None

        try:
            user = UserAuthService.get_or_create_user(
                keycloak_id=user_info.get("sub"),
                username=user_info.get("preferred_username") or username
            )
        except Exception as exc:
            logger.exception("Failed to get_or_create_user: %s", exc)
            return None

        if not user.is_staff:
            user.is_staff = True
            user.save(update_fields=["is_staff"])

        if not user.is_superuser:
            user.is_superuser = True
            user.save(update_fields=["is_superuser"])

        return user

    def get_user(self, user_id):
        User = get_user_model()
        try:
            return User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return None