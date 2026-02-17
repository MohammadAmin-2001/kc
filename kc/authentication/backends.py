from django.utils.translation import gettext_lazy as _
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from typing import Optional, Tuple
import logging
from functools import lru_cache

from .clients import KeycloakAuthClient
from ..administrator.clients import KeycloakAdminClient
from .services import UserAuthService
from ..config import KeycloakConfig
from ..exceptions import KeycloakAuthenticationError, KeycloakConnectionError

logger = logging.getLogger(__name__)

# Initialize Keycloak client
_keycloak_client = None
_keycloak_admin = None


@lru_cache(maxsize=1)
def get_config():
    """Get kc Config (singleton)"""
    config = KeycloakConfig()
    return config


def get_keycloak_client() -> KeycloakAuthClient:
    """Lazy initialization of Keycloak client"""
    global _keycloak_client
    if _keycloak_client is None:
        _keycloak_client = KeycloakAuthClient(get_config())
    return _keycloak_client


def get_keycloak_admin() -> KeycloakAdminClient:
    """Lazy initialization of Keycloak client"""
    global _keycloak_admin
    if _keycloak_admin is None:
        _keycloak_admin = KeycloakAdminClient(get_config())
    return _keycloak_admin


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
        self.keycloak: KeycloakAuthClient = get_keycloak_client()
        self.keycloak_admin: KeycloakAdminClient = get_keycloak_admin()
        self.config = get_config()
    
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
        return self.authenticate_credentials(request,token)
    
    def authenticate_credentials(self, request, token: str) -> Tuple:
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
        
        
        # Terminate Session if session ip and current ip is not equal.
        
        if self.config.SESSION_IP_CONSISTENCY_CHECK:
            self.check_ip_consistency(request=request,user_id=keycloak_id,token=token)
        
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
    
    def check_ip_consistency(self,request,user_id,token):
            decode_token = self.keycloak.decode_token(token)
            get_session_id = decode_token.get('sid')
            get_user_sessions = self.keycloak_admin.get_sessions(user_id=user_id)
            get_session_ip = [session['ipAddress'] for session in get_user_sessions if session['id'] == get_session_id][0]
            current_request_ip = request.META.get('REMOTE_ADDR')
            if get_session_ip != current_request_ip:
                self.keycloak_admin.kill_session(session_id=get_session_id)
                raise AuthenticationFailed(_("Your Session ip is not equal with current ip. (Please Create new Session)"))

