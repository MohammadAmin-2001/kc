from django.contrib.auth.backends import BaseBackend
from django.contrib.auth import get_user_model
import logging
import os 

from ..authentication.clients import KeycloakAuthClient
from ..authentication.services import UserAuthService
from ..config import KeycloakConfig

logger = logging.getLogger(__name__)

# Initialize Keycloak client
_keycloak_client = None


def get_keycloak_client():
    """Lazy initialization of Keycloak client"""
    global _keycloak_client
    if _keycloak_client is None:
        _keycloak_client = KeycloakAuthClient(KeycloakConfig())
    return _keycloak_client


class KeycloakAdminBackend(BaseBackend):
    """
    settings.py
    Django authentication backend class for authentication admin panel 
    
    AUTHENTICATION_BACKENDS = [
    'kc.admin.backends.KeycloakAdminBackend',
    'django.contrib.auth.backends.ModelBackend',
]
    """
    def authenticate(self, request, username=None, password=None, **kwargs):
        if not username or not password:
            return None

        otp_code = request.POST.get("otp_code") if request else None

        try:
            kc = KeycloakAuthClient()
        except Exception as e:
            logger.exception("Failed to create KeycloakAuthClient: %s", e)
            return None

        try:
            tokens = kc.direct_login(username=username, password=password, totp=otp_code)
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
        
        admin_group_name = os.getenv("KC_ADMIN_GROUP_NAME",'admin')
        if  admin_group_name not in groups:
            logger.info("User %s is not in %s group: %s", username, admin_group_name, groups)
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

        if request and hasattr(request, 'session'):
            request.session['keycloak_access_token'] = tokens.get('access_token')
            request.session['keycloak_refresh_token'] = tokens.get('refresh_token')
            if 'id_token' in tokens:
                request.session['keycloak_id_token'] = tokens.get('id_token')
            logger.info(f"Stored Keycloak tokens in session for user {username}")

        return user

    def get_user(self, user_id):
        User = get_user_model()
        try:
            return User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return None
