"""
Service layer for authentication business logic.
Handles user creation, management, and synchronization.
"""
import logging
from typing import  Optional
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q 
from django.utils import timezone
import uuid


from ..models import KeycloakProfile
from ..exceptions import KeycloakValidationError

logger = logging.getLogger(__name__)
User = get_user_model()


class UserAuthService:
    """Service for managing user authentication operations"""
    
    @staticmethod
    @transaction.atomic
    def get_or_create_user(keycloak_id: str, username: str) -> User:
        """
        Get or create user based on Keycloak ID and username.
        
        Args:
            keycloak_id: Keycloak subject identifier (UUID)
            username: Username from Keycloak
            user_info: Optional user info dict for creating/updating profile
            
        Returns:
            User instance
            
        Raises:
            KeycloakValidationError: If required data is missing
            
        """
        
        
        if not keycloak_id or not username:
            raise KeycloakValidationError("Both keycloak_id and username are required")
        
        
        try:
            keycloak_uuid = uuid.UUID(keycloak_id)
        except (ValueError, AttributeError):
            raise KeycloakValidationError(f"Invalid keycloak_id format: {keycloak_id}")
        
        try:
            # Try to find existing Keycloak profile
            profile = KeycloakProfile.objects.select_related('user').get(Q(keycloak_id=keycloak_uuid) | Q(username=username))
            logger.debug(f"Found existing user for Keycloak ID: {keycloak_uuid} oR username: {username}")
        
            
            # Update last login
            profile.last_login = timezone.now()
            profile.keycloak_id=keycloak_uuid
            profile.save(update_fields=['last_login', 'keycloak_id'])

            
            return profile.user
            
        except KeycloakProfile.DoesNotExist:
            logger.info(f"Creating new user for Keycloak ID: {keycloak_uuid}, username: {username}")
            
            # Check if Django user already exists by username
            try:
                user = User.objects.get(username=username)
                logger.info(f"Found existing Django user: {username}, linking to Keycloak profile")
                
                # Make sure user has unusable password (managed by Keycloak)
                if user.has_usable_password():
                    user.set_unusable_password()
                    user.save(update_fields=['password'])
                
            except User.DoesNotExist:
                # Create new Django user
                logger.info(f"Creating new Django user: {username}")
                
                user = User.objects.create(
                    username=username,
                )
                # Set unusable password (authentication via Keycloak only)
                user.set_unusable_password()
                user.save()
            
            # Create Keycloak profile
            profile = KeycloakProfile.objects.create(
                keycloak_id=keycloak_uuid,
                user=user,
                username=username,
            )
            
            logger.info(f"Created Keycloak profile for user: {username}")
            
            return user

    @staticmethod
    def get_user_by_keycloak_id(keycloak_id: str) -> Optional[User]:
        """
        Get Django user by Keycloak ID.
        
        Args:
            keycloak_id: Keycloak subject identifier
            
        Returns:
            User instance or None
        """
        try:
            keycloak_uuid = uuid.UUID(keycloak_id)
            profile = KeycloakProfile.objects.select_related('user').get(keycloak_id=keycloak_uuid)
            return profile.user
        except (KeycloakProfile.DoesNotExist, ValueError):
            return None
    
    @staticmethod
    def get_profile_by_username(username: str) -> Optional[KeycloakProfile]:
        """
        Get KeycloakProfile by username.
        
        Args:
            username: Username
            
        Returns:
            KeycloakProfile instance or None
        """
        try:
            return KeycloakProfile.objects.select_related('user').get(username=username)
        except KeycloakProfile.DoesNotExist:
            return None