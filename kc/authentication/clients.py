import logging
from typing import Dict, Optional
import urllib.parse
import requests
import jwt
from jwt.algorithms import RSAAlgorithm
import json

from ..config import KeycloakConfig
from ..exceptions import (
    KeycloakAuthenticationError,
    KeycloakConnectionError,
)

logger = logging.getLogger(__name__)


class KeycloakAuthClient:
    """
    Client for Keycloak authentication operations.
    Handles OAuth2/OIDC flows for user authentication and direct login.
    """
    
    def __init__(self, config: Optional[KeycloakConfig] = None):
        """
        Initialize Keycloak authentication client.
        
        Args:
            config: KeycloakConfig instance (creates default if not provided)
        """
        self.config = config or KeycloakConfig()
        self.config.validate_auth_config()
        
        # OAuth endpoints
        self.authorization_endpoint = self.config.AUTHORIZATION_ENDPOINT
        self.token_endpoint = self.config.TOKEN_ENDPOINT
        self.userinfo_endpoint = self.config.USERINFO_ENDPOINT
        self.logout_endpoint = self.config.LOGOUT_ENDPOINT
        self.cert_endpoint = self.config.CERT_ENDPOINT
        self.inspect_token = self.config.INSPECT_ENDPOINT
        
        # Client credentials
        self.client_id = self.config.CLIENT_ID
        self.client_secret = self.config.CLIENT_SECRET
        self.scopes = self.config.SCOPES
        
        # HTTP settings
        self.timeout = self.config.REQUEST_TIMEOUT
        
        logger.info(f"Initialized KeycloakAuthClient for realm: {self.config.REALM}")
    
    def get_authorization_url(
        self,
        redirect_uri: str,
        state: Optional[str] = None,
        scope: Optional[str] = None
    ) -> str:
        """
        Build authorization URL for OAuth2 authorization code flow.
        
        Args:
            redirect_uri: Callback URL after authentication
            state: Optional state parameter for CSRF protection
            scope: Optional custom scopes (uses default if not provided)
            
        Returns:
            Complete authorization URL
        """
        query_params = {
            "client_id": self.client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": scope or self.scopes,
        }
        
        if state:
            query_params["state"] = state
        
        url = f"{self.authorization_endpoint}?{urllib.parse.urlencode(query_params)}"
        logger.debug(f"Generated authorization URL for redirect_uri: {redirect_uri}")
        return url
    
    def exchange_code_for_token(self, code: str, redirect_uri: str) -> Dict:
        """
        Exchange authorization code for tokens.
        
        Args:
            code: Authorization code from callback
            redirect_uri: Same redirect URI used in authorization
            
        Returns:
            Dict with access_token, refresh_token, etc.
            
        Raises:
            KeycloakAuthenticationError: If token exchange fails
            KeycloakConnectionError: If connection fails
        """
        data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": self.client_id,
            "client_secret": self.client_secret,
        }
        
        try:
            logger.debug("Exchanging authorization code for tokens")
            response = requests.post(
                self.token_endpoint,
                data=data,
                timeout=self.timeout,
                verify=self.config.VERIFY_CONNECTION
            )
            response.raise_for_status()
            
            tokens = response.json()
            logger.info("Successfully exchanged code for tokens")
            return tokens
            
        except requests.HTTPError as e:
            logger.error(f"Token exchange failed: {e.response.text if e.response else str(e)}")
            raise KeycloakAuthenticationError(f"Token exchange failed: {str(e)}")
        except requests.RequestException as e:
            logger.error(f"Connection error during token exchange: {str(e)}")
            raise KeycloakConnectionError(f"Failed to connect to Keycloak: {str(e)}")
    
    def direct_login(self, username: str, password: str,totp:str=None) -> Dict:
        """
        Direct login using Resource Owner Password Credentials grant.
        
        Args:
            username: User's username
            password: User's password
            totp: otp code
            
        Returns:
            Dict with tokens
            
        Raises:
            KeycloakAuthenticationError: If login fails
            KeycloakConnectionError: If connection fails
        """
        data = {
            "grant_type": "password",
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "scope": self.scopes,
            "username": username,
            "password": password
        }
        if totp:
            data["totp"] = totp
        try:
            logger.debug(f"Direct login attempt for username: {username}")
            response = requests.post(
                self.token_endpoint,
                data=data,
                timeout=self.timeout,
                verify=self.config.VERIFY_CONNECTION
            )
            
            response.raise_for_status()
            result = response.json()
            logger.info(f"Successfully logged in user: {username}")
            return result
            
        except requests.HTTPError as e:
            logger.warning(f"Login failed for {username}: {e.response.text if e.response else str(e)}")
            raise KeycloakAuthenticationError("Invalid credentials")
        except requests.RequestException as e:
            logger.error(f"Connection error during login: {str(e)}")
            raise KeycloakConnectionError(f"Failed to connect to Keycloak: {str(e)}")
    
    def get_user_info(self, access_token: str) -> Dict:
        """
        Fetch user information using access token.
        
        Args:
            access_token: Valid access token
            
        Returns:
            Dict with user attributes (sub, email, name, etc.)
            
        Raises:
            KeycloakAuthenticationError: If token is invalid
            KeycloakConnectionError: If connection fails
        """
        headers = {"Authorization": f"Bearer {access_token}"}
        
        try:
            logger.debug("Fetching user info from Keycloak")
            response = requests.get(
                self.userinfo_endpoint,
                headers=headers,
                timeout=self.timeout,
                verify=self.config.VERIFY_CONNECTION
            )
            response.raise_for_status()
            
            user_info = response.json()
            logger.debug(f"Retrieved user info for sub: {user_info.get('sub')}")
            return user_info
            
        except requests.HTTPError as e:
            logger.error(f"User info request failed: {e.response.text if e.response else str(e)}")
            raise KeycloakAuthenticationError("Invalid or expired token")
        except requests.RequestException as e:
            logger.error(f"Connection error during user info retrieval: {str(e)}")
            raise KeycloakConnectionError(f"Failed to connect to Keycloak: {str(e)}")
            
    def refresh_token(self, refresh_token: str) -> Dict:
        """
        Get new access token using refresh token.
        
        Args:
            refresh_token: Valid refresh token
            
        Returns:
            Dict with new tokens
            
        Raises:
            KeycloakAuthenticationError: If refresh fails
            KeycloakConnectionError: If connection fails
        """
        payload = {
            "grant_type": "refresh_token",
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "refresh_token": refresh_token
        }
        
        try:
            logger.debug("Refreshing access token")
            response = requests.post(
                self.token_endpoint,
                data=payload,
                timeout=self.timeout,
                verify=self.config.VERIFY_CONNECTION
            )
            response.raise_for_status()
            
            tokens = response.json()
            logger.info("Successfully refreshed access token")
            return tokens
            
        except requests.HTTPError as e:
            logger.warning(f"Token refresh failed: {e.response.text if e.response else str(e)}")
            raise KeycloakAuthenticationError("Refresh token expired or invalid")
        except requests.RequestException as e:
            logger.error(f"Connection error during token refresh: {str(e)}")
            raise KeycloakConnectionError(f"Failed to connect to Keycloak: {str(e)}")
    
    def logout(self, refresh_token: str) -> None:
        """
        Logout user by invalidating refresh token.
        
        Args:
            refresh_token: Refresh token to invalidate
            
        Raises:
            KeycloakAuthenticationError: If logout fails
            KeycloakConnectionError: If connection fails
        """
        payload = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "refresh_token": refresh_token
        }
        
        try:
            logger.debug("Logging out user")
            response = requests.post(
                self.logout_endpoint,
                data=payload,
                timeout=self.timeout,
                verify=self.config.VERIFY_CONNECTION
            )
            response.raise_for_status()
            
            logger.info("Successfully logged out user")
            
        except requests.HTTPError as e:
            logger.error(f"Logout failed: {e.response.text if e.response else str(e)}")
            raise KeycloakAuthenticationError(f"Logout failed: {str(e)}")
        except requests.RequestException as e:
            logger.error(f"Connection error during logout: {str(e)}")
            raise KeycloakConnectionError(f"Failed to connect to Keycloak: {str(e)}")
    
    def decode_token(
        self,
        token: str,
        expected_audience: Optional[str] = "account",
        verify: bool = True
    ) -> Dict:
        """
        Decode and validate JWT token using Keycloak's public keys.
        
        Args:
            token: JWT token to decode
            expected_audience: Expected audience claim
            verify: Whether to verify signature and claims
            
        Returns:
            Decoded token payload
            
        Raises:
            KeycloakAuthenticationError: If token validation fails
        """
        try:
            if not verify:
                return jwt.decode(token, options={"verify_signature": False})
            
            # Fetch JWKS
            logger.debug("Fetching JWKS from Keycloak")
            jwks_response = requests.get(self.cert_endpoint, timeout=self.timeout)
            jwks_response.raise_for_status()
            jwks = jwks_response.json()
            
            # Get key ID from token header
            kid = jwt.get_unverified_header(token)["kid"]
            
            # Find matching key
            key_data = next(
                (k for k in jwks["keys"]
                 if k["kid"] == kid and k.get("use") == "sig" and k.get("alg") == "RS256"),
                None
            )
            
            if not key_data:
                raise KeycloakAuthenticationError(f"No matching key found for kid: {kid}")
            
            # Convert to public key
            public_key = RSAAlgorithm.from_jwk(json.dumps(key_data))
            
            # Decode and validate
            logger.debug("Decoding and validating JWT token")
            decoded = jwt.decode(
                token,
                key=public_key,
                algorithms=["RS256"],
                audience=expected_audience,
                options={"verify_exp": True, "verify_aud": True}
            )
            
            logger.debug(f"Successfully validated token for sub: {decoded.get('sub')}")
            return decoded
            
        except jwt.PyJWTError as e:
            logger.error(f"Token validation failed: {str(e)}")
            raise KeycloakAuthenticationError(f"Invalid token: {str(e)}")
        except requests.RequestException as e:
            logger.error(f"Failed to fetch JWKS: {str(e)}")
            raise KeycloakConnectionError(f"Failed to connect to Keycloak: {str(e)}")
    
    def introspect_token(self, token: str, token_type_hint: str = "refresh_token") -> Dict:
        """
        Introspect a token to check if it's active and get metadata.
        
        Args:
            token: Token to introspect (refresh_token or access_token)
            token_type_hint: Type of token ("refresh_token" or "access_token")
            
        Returns:
            Dict with token info including 'active' boolean
            Example: {'active': True, 'exp': 1234567890, 'sub': 'user-id', ...}
            
        Raises:
            KeycloakAuthenticationError: If introspection fails
            KeycloakConnectionError: If connection fails
        """
        payload = {
            "token": token,
            "token_type_hint": token_type_hint
        }
        
        auth = (self.client_id, self.client_secret)
        
        try:
            logger.debug(f"Introspecting {token_type_hint}")
            response = requests.post(
                self.inspect_token,
                data=payload,
                auth=auth,
                timeout=self.timeout,
                verify=self.config.VERIFY_CONNECTION
            )
            response.raise_for_status()
            
            info = response.json()
            is_active = info.get('active', False)
            logger.info(f"Token introspection result: active={is_active}")
            return info
            
        except requests.HTTPError as e:
            logger.error(f"Token introspection failed: {e.response.text if e.response else str(e)}")
            raise KeycloakAuthenticationError("Token introspection failed")
        except requests.RequestException as e:
            logger.error(f"Connection error during token introspection: {str(e)}")
            raise KeycloakConnectionError(f"Failed to connect to Keycloak: {str(e)}")
    
    def is_token_active(self, token: str, token_type_hint: str = "refresh_token") -> bool:
        """
        Check if a token is still active in Keycloak.
        
        Args:
            token: Token to check
            token_type_hint: Type of token ("refresh_token" or "access_token")
            
        Returns:
            True if token is active, False otherwise
        """
        try:
            info = self.introspect_token(token, token_type_hint)
            return info.get('active', False)
        except Exception as e:
            logger.warning(f"Token active check failed: {str(e)}")
            return False
    