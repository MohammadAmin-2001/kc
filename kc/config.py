from typing import Optional
from django.conf import settings
from os import getenv


class KeycloakConfig:
    """
    Configuration class for Keycloak.
    Priority: Django settings > Environment variables > Defaults
    """
    
    # Server Configuration
    @property
    def SERVER_URL(self) -> str:
        """Base Keycloak server URL (e.g., http://localhost:8080)"""
        return getattr(
            settings,
            'KEYCLOAK_SERVER_URL',
            getenv('KC_SERVER_URL','http://localhost:18086')
        )
    
    @property
    def REALM(self) -> str:
        """Keycloak realm name"""
        return getattr(
            settings,
            'KEYCLOAK_REALM',
            getenv('KC_REALM', 'roshan')
        )
    
    @property
    def CLIENT_ID(self) -> str:
        """OAuth client ID"""
        return getattr(
            settings,
            'KEYCLOAK_CLIENT_ID',
            getenv('KC_CLIENT_ID', 'test_client')
        )
    
    @property
    def CLIENT_SECRET(self) -> str:
        """OAuth client secret"""
        secret = getattr(
            settings,
            'KEYCLOAK_CLIENT_SECRET',
            getenv('KC_CLIENT_SECRET', '3QPJ9gSGFNEFk9zoOC0pbG2trK3K4F6f')
        )
        if not secret:
            raise ValueError(
                "Keycloak client secret must be configured via "
                "KEYCLOAK_CLIENT_SECRET setting or KC_CLIENT_SECRET env var"
            )
        return secret
    
    @property
    def SCOPES(self) -> str:
        """OAuth scopes"""
        return getattr(
            settings,
            'KEYCLOAK_SCOPES',
            getenv('KC_SCOPES', 'openid email profile')
        )
    
    # Admin Configuration
    @property
    def ADMIN_USERNAME(self) -> Optional[str]:
        """Keycloak admin username"""
        return getattr(
            settings,
            'KEYCLOAK_ADMIN_USERNAME',
            getenv('KC_ADMIN_USERNAME')
        )
    
    @property
    def ADMIN_PASSWORD(self) -> Optional[str]:
        """Keycloak admin password"""
        return getattr(
            settings,
            'KEYCLOAK_ADMIN_PASSWORD',
            getenv('KC_ADMIN_PASSWORD')
        )
    
    @property
    def ADMIN_REALM(self) -> str:
        """Admin realm (usually 'master')"""
        return getattr(
            settings,
            'KEYCLOAK_ADMIN_REALM',
            getenv('KC_ADMIN_REALM', 'master')
        )
    
    @property
    def ADMIN_CLIENT_ID(self) -> str:
        """Admin client ID"""
        return getattr(
            settings,
            'KEYCLOAK_ADMIN_CLIENT_ID',
            getenv('KC_ADMIN_CLIENT_ID', 'admin-cli')
        )
    
    @property
    def SESSION_IP_CONSISTENCY_CHECK(self) -> str:
        """Check session ip  with Request ip are same or not"""
        return getattr(
            settings,
            'KEYCLOAK_SESSION_IP_CONSISTENCY_CHECK',
            getenv('KC_SESSION_IP_CONSISTENCY_CHECK', "false").lower() in ['1','true','yes']
        )
    
    # Computed Properties
    @property
    def ISSUER(self) -> str:
        """Full realm issuer URL"""
        return f"{self.SERVER_URL}/realms/{self.REALM}"
    
    @property
    def AUTHORIZATION_ENDPOINT(self) -> str:
        return f"{self.ISSUER}/protocol/openid-connect/auth"
    
    @property
    def TOKEN_ENDPOINT(self) -> str:
        return f"{self.ISSUER}/protocol/openid-connect/token"
    
    @property
    def USERINFO_ENDPOINT(self) -> str:
        return f"{self.ISSUER}/protocol/openid-connect/userinfo"
    
    @property
    def LOGOUT_ENDPOINT(self) -> str:
        return f"{self.ISSUER}/protocol/openid-connect/logout"
    
    @property
    def CERT_ENDPOINT(self) -> str:
        return f"{self.ISSUER}/protocol/openid-connect/certs"
    
    @property
    def INSPECT_ENDPOINT(self) -> str:
        return f"{self.ISSUER}/protocol/openid-connect/token/introspect"
    
    # Timeout Configuration
    @property
    def REQUEST_TIMEOUT(self) -> int:
        """HTTP request timeout in seconds"""
        return getattr(
            settings,
            'KEYCLOAK_REQUEST_TIMEOUT',
            int(getenv('KC_REQUEST_TIMEOUT', '60'))
        )
    
    # Verify Connection
    @property
    def VERIFY_CONNECTION(self) -> bool:
        """HTTP verify request"""
        return getattr(
            settings,
            'KEYCLOAK_VERIFY_CONNECTION',
            getenv("KC_VERIFY_CONNECTION", "0").lower() in ("1", "true", "yes")
        )
    
    # Validation
    def validate_auth_config(self):
        """Validate authentication configuration"""
        required = ['SERVER_URL', 'CLIENT_ID', 'CLIENT_SECRET', 'SERVER_URL', 'REALM']
        missing = [attr for attr in required if not getattr(self, attr, None)]
        if missing:
            raise ValueError(f"Missing required Keycloak auth config: {', '.join(missing)}")
    
    def validate_admin_config(self):
        """Validate admin configuration"""
        if not self.ADMIN_USERNAME or not self.ADMIN_PASSWORD:
            raise ValueError(
                "Admin credentials must be configured via "
                "KEYCLOAK_ADMIN_USERNAME and KEYCLOAK_ADMIN_PASSWORD"
            )