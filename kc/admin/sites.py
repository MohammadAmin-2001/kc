from django.contrib.admin import AdminSite
from django.contrib.auth import logout as auth_logout
from django.shortcuts import redirect
from django.urls import reverse
from django.contrib import messages
import logging

from ..authentication.clients import KeycloakAuthClient
from ..config import KeycloakConfig

logger = logging.getLogger(__name__)


class KeycloakAdminSite(AdminSite):
    """
    Custom Admin Site that integrates with Keycloak for session management.
    
    Features:
    - Logout from Django also logs out from Keycloak
    - Stores tokens in session for session management
    """    
    def logout(self, request, extra_context=None):
        """
        Override logout to also logout from Keycloak.
        
        This ensures that when admin logs out from Django,
        they are also logged out from Keycloak SSO.
        """
        # Get refresh token from session
        refresh_token = request.session.get('keycloak_refresh_token')
        
        if refresh_token:
            try:
                config = KeycloakConfig()
                keycloak = KeycloakAuthClient(config)
                keycloak.logout(refresh_token)
                logger.info(f"User {request.user.username} logged out from Keycloak")
            except Exception as e:
                logger.warning(f"Failed to logout from Keycloak: {str(e)}")
        else:
            logger.warning(f"No refresh token found in session for user {request.user.username}")
        
        if 'keycloak_access_token' in request.session:
            del request.session['keycloak_access_token']
        if 'keycloak_refresh_token' in request.session:
            del request.session['keycloak_refresh_token']
        if 'keycloak_id_token' in request.session:
            del request.session['keycloak_id_token']
        
        auth_logout(request)
        
        messages.success(request, "You have been logged out successfully.")
        return redirect(reverse('admin:login'))

keycloak_admin_site = KeycloakAdminSite(name='keycloak_admin')
