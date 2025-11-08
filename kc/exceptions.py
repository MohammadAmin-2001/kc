class KeycloakError(Exception):
    """Base exception for all Keycloak-related errors"""
    pass


class KeycloakAuthenticationError(KeycloakError):
    """Raised when authentication fails"""
    pass


class KeycloakAdminError(KeycloakError):
    """Raised when admin operations fail"""
    pass


class KeycloakConnectionError(KeycloakError):
    """Raised when connection to Keycloak fails"""
    pass


class KeycloakValidationError(KeycloakError):
    """Raised when data validation fails"""
    pass


class KeycloakUserNotFoundError(KeycloakError):
    """Raised when user is not found"""
    pass


class KeycloakRoleNotFoundError(KeycloakError):
    """Raised when role is not found"""
    pass