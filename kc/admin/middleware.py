"""
Middleware for Keycloak session management.
Validates sessions and handles token refresh/logout.
"""
from django.contrib.auth import logout
from django.shortcuts import redirect
from django.urls import reverse
import logging
import time
from os import getenv
from ..authentication.clients import KeycloakAuthClient
from ..config import KeycloakConfig
from ..exceptions import KeycloakAuthenticationError, KeycloakError

logger = logging.getLogger(__name__)


class KeycloakSessionMiddleware:
    """
    Middleware to validate Keycloak sessions for admin users.
    
    Features:
    - Validates access token on each admin request
    - Auto-refreshes expired tokens
    - Logs out users if token refresh fails (session killed in Keycloak)
    - Only applies to admin panel requests
    """
    
    def __init__(self, get_response):
        self.get_response = get_response
        self.keycloak = None
    
    def __call__(self, request):
        # Only check for authenticated admin users
        if (request.user.is_authenticated and 
            request.user.is_staff and 
            request.path.startswith("/admin/")):
            

            # Skip login/logout pages to avoid redirect loops
            if not any(x in request.path for x in ['/admin/login/', '/admin/logout/']):
                if not self._validate_keycloak_session(request):
                    # Session invalid - logout user
                    logger.warning(f"Invalid Keycloak session for user {request.user.username}")
                    logout(request)
                    return redirect(reverse('admin:login'))
            if request.path in ['/admin/logout/']:
                self._logout_from_kc(request=request)
                
        response = self.get_response(request)
        return response
    
    def _logout_from_kc(self,request):
        refresh_token = request.session.get('keycloak_refresh_token')
        if not self.keycloak:
            try:
                config = KeycloakConfig()
                self.keycloak = KeycloakAuthClient(config)
            except Exception as e:
                logger.error(f"Failed to initialize Keycloak client: {str(e)}")
                return False
        try:
            self.keycloak.logout(refresh_token=refresh_token)
        except KeycloakError as e:
            logger.error(f"Unexpected error from keycloak: {str(e)}")
            return False

    
    def _validate_keycloak_session(self, request):
        """
        Validate Keycloak session by checking/refreshing token.
        
        Returns:
            bool: True if session is valid, False otherwise
        """
        access_token = request.session.get('keycloak_access_token')
        refresh_token = request.session.get('keycloak_refresh_token')
        
        if not refresh_token:
            logger.debug("No refresh token in session")
            return False
        

        if not self.keycloak:
            try:
                config = KeycloakConfig()
                self.keycloak = KeycloakAuthClient(config)
            except Exception as e:
                logger.error(f"Failed to initialize Keycloak client: {str(e)}")
                return False

        is_token_active = self.keycloak.is_token_active(refresh_token)
        if not is_token_active:
            return False
        
        if access_token:
            try:
                payload = self.keycloak.decode_token(access_token, verify=True)
                
                exp_time = payload.get('exp', 0)
                current_time = time.time()
                
                if exp_time - current_time > 120:
                    logger.debug("Access token is still valid")
                    return True
                else:
                    logger.debug("Access token is about to expire, refreshing...")
            except Exception as e:
                logger.debug(f"Access token validation failed: {str(e)}")
        
        try:
            logger.info(f"Refreshing token for user {request.user.username}")
            new_tokens = self.keycloak.refresh_token(refresh_token)
            
            request.session['keycloak_access_token'] = new_tokens.get('access_token')
            request.session['keycloak_refresh_token'] = new_tokens.get('refresh_token')
            if 'id_token' in new_tokens:
                request.session['keycloak_id_token'] = new_tokens.get('id_token')
            
            logger.info(f"Token refreshed successfully for user {request.user.username}")
            return True
            
        except KeycloakAuthenticationError as e:
            logger.warning(f"Token refresh failed for {request.user.username}: {str(e)}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error refreshing token: {str(e)}")
            return False
