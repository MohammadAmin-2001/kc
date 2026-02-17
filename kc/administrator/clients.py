import logging
from typing import List, Dict, Optional, Union
from keycloak import KeycloakAdmin
from keycloak.exceptions import (
    KeycloakGetError, 
    KeycloakPostError, 
    KeycloakDeleteError,
    raise_error_from_response
)

from ..config import KeycloakConfig
from ..exceptions import (
    KeycloakAdminError,
    KeycloakUserNotFoundError,
    KeycloakConnectionError
)

logger = logging.getLogger(__name__)


class KeycloakAdminClient:
    """
    Administrative client for Keycloak user and group management.
    Provides CRUD operations using python-keycloak
    """
    
    def __init__(self, config: Optional[KeycloakConfig] = None):
        """
        Initialize Keycloak admin client.
        
        Args:
            config: KeycloakConfig instance
            
        Raises:
            KeycloakConnectionError: If connection fails
            ValueError: If admin credentials are not configured
        """
        self.config = config or KeycloakConfig()
        self.config.validate_admin_config()
        
        try:
            # Initialize KeycloakAdmin with admin credentials
            self.keycloak_admin = KeycloakAdmin(
                server_url=self.config.SERVER_URL,
                username=self.config.ADMIN_USERNAME,
                password=self.config.ADMIN_PASSWORD,
                realm_name=self.config.REALM,
                user_realm_name=self.config.ADMIN_REALM, 
                client_id=self.config.ADMIN_CLIENT_ID,
                verify=self.config.VERIFY_CONNECTION
            )
            _ = self.keycloak_admin.get_server_info()
                
            logger.info(f"Initialized KeycloakAdminClient for realm: {self.config.REALM}")
            
        except Exception as e:
            logger.error(f"Failed to initialize Keycloak admin client: {str(e)}")
            raise KeycloakConnectionError(f"Failed to connect to admin keycloak: {str(e)}")
    
    # ==================== USER CRUD ====================
    
    def create_user(
        self,
        username: str,
        password: str,
        email: Optional[str]="",
        first_name: str = "",
        last_name: str = "",
        enabled: bool = True,
        email_verified: bool = False,
        temporary_password: bool = False,
    ) -> str:
        """
        Create a new user in Keycloak.
        
        Args:
            username: Username (required)
            password: Initial password (required)
            email: Email address (Optional)
            first_name: First name
            last_name: Last name
            enabled: Whether user is enabled
            email_verified: Whether email is verified
            temporary_password: User must not change password on first login
            
        Returns:
            User ID (UUID string)
            
        Example:
            user_id = client.create_user(
                username="john.doe",
                email="john@example.com",
                password="TempPass123!",
                first_name="John",
                last_name="Doe"
            )
        """
        try:
            payload = {
                "username": username,
                "email": email if email else  f"{username}@gmail.com",
                "firstName": first_name if first_name else f"{username}_firstName",
                "lastName": last_name if last_name else f"{last_name}_lastname",
                "enabled": enabled,
                "emailVerified": email_verified,
            }

            
            user_id = self.keycloak_admin.create_user(payload, exist_ok=False)
            logger.info(f"Created user: {username} with ID: {user_id}")
            
            if password:
                self.set_user_password(user_id, password, temporary=temporary_password)
            
            return user_id
            
        except KeycloakPostError as e:
            logger.error(f"Failed to create user {username}: {str(e)}")
            raise KeycloakAdminError(f"Failed to create user: {str(e)}")
    
    def get_user(self, user_id: str) -> Dict:
        """Get user by ID"""
        try:
            user = self.keycloak_admin.get_user(user_id)
            logger.debug(f"Retrieved user: {user_id}")
            return user
        except KeycloakGetError as e:
            raise KeycloakUserNotFoundError(f"User not found: {str(e)}")
    
    def get_user_by_username(self, username: str, get_id: bool = False) :
        """Get user by username"""
        try:
            users = self.keycloak_admin.get_users({"username": username})
            return users[0]["id"] if get_id else users[0]
        except Exception as e:
            logger.error(f"Failed to get user by username {username}: {str(e)}")
            return None
    
    def list_users(
        self,
        first: int = 0,
        max: int = 100,
        search: Optional[str] = None
    ) -> List[Dict]:
        """
        List users with pagination.
        
        Args:
            first: First result index
            max: Maximum results
            search: Search string
            
        Returns:
            List of user dicts
        """
        try:
            query_params = {"first": first, "max": max}
            if search:
                query_params["search"] = search
            
            users = self.keycloak_admin.get_users(query_params)
            logger.info(f"Retrieved {len(users)} users")
            return users
        except Exception as e:
            logger.error(f"Failed to list users: {str(e)}")
            raise KeycloakAdminError(f"Failed to list users: {str(e)}")
    
    def delete_user(self, user_id: str) -> None:
        """Delete a user permanently"""
        try:
            self.keycloak_admin.delete_user(user_id)
            logger.warning(f"DELETED user: {user_id}")
        except KeycloakDeleteError as e:
            raise KeycloakAdminError(f"Failed to delete user: {str(e)}")
    
    def set_user_password(self, user_id: str, password: str, temporary: bool = False) -> None:
        """Set user password"""
        try:
            self.keycloak_admin.set_user_password(user_id, password, temporary=temporary)
            logger.info(f"Set password for user: {user_id}")
        except Exception as e:
            raise KeycloakAdminError(f"Failed to set password: {str(e)}")
    
    # ==================== GROUP CRUD ====================
    
    def create_group(
        self,
        name: str,
        parent_id: Optional[str] = None,
    ) -> str:
        """
        Create a new group.
        
        Args:
            name: Group name (required)
            parent_id: Parent group ID for subgroups (optional)
            
        Returns:
            Group ID (UUID string)
            
        Example:
            # Create top-level group
            group_id = client.create_group("Developers")
            
            # Create subgroup
            subgroup_id = client.create_group("Backend", parent_id=group_id)
        """
        try:
            payload = {"name": name}
            
            if parent_id:
                group_id = self.keycloak_admin.create_group(
                    payload, 
                    parent=parent_id, 
                    skip_exists=False
                )
            else:
                group_id = self.keycloak_admin.create_group(
                    payload, 
                    skip_exists=False
                )
            
            logger.info(f"Created group: {name} with ID: {group_id}")
            return group_id
            
        except KeycloakPostError as e:
            logger.error(f"Failed to create group {name}: {str(e)}")
            raise KeycloakAdminError(f"Failed to create group: {str(e)}")
    
    def get_group(self, group_id: str) -> Dict:
        """
        Get group by ID.
        
        Args:
            group_id: Group ID (UUID)
            
        Returns:
            Group dict with attributes
            
        Example:
            group = client.get_group("abc123...")
            print(group['name'], group['path'])
        """
        try:
            group = self.keycloak_admin.get_group(group_id)
            logger.debug(f"Retrieved group: {group_id}")
            return group
        except KeycloakGetError as e:
            logger.error(f"Group not found: {group_id}")
            raise KeycloakAdminError(f"Group not found: {str(e)}")
    
    def get_group_by_name(self, name: str, parent_id: Optional[str] = None) -> Optional[Dict]:
        """
        Get group by name.
        
        Args:
            name: Group name
            parent_id: Parent group ID to search within (optional)
            
        Returns:
            Group dict if found, None otherwise
        """
        try:
            groups = self.list_groups()
            
            for group in groups:
                if group['name'] == name:
                    # If parent_id specified, check if it matches
                    if parent_id:
                        # Get full group details to check parent
                        full_group = self.get_group(group['id'])
                        # This is a simplified check, you may need to traverse path
                        if parent_id in full_group.get('path', ''):
                            return group
                    else:
                        return group
            
            return None
        except Exception as e:
            logger.error(f"Failed to get group by name {name}: {str(e)}")
            return None
    
    def list_groups(
        self,
        first: int = 0,
        max: int = 100,
        search: Optional[str] = None
    ) -> List[Dict]:
        """
        List all groups.
        
        Args:
            first: First result index (for pagination)
            max: Maximum results
            search: Search string to filter groups
            
        Returns:
            List of group dicts (includes subgroups)
            
        Example:
            # Get all groups
            groups = client.list_groups()
            for group in groups:
                print(f"{group['name']} - {group['path']}")
                
            # Search groups
            dev_groups = client.list_groups(search="dev")
        """
        try:
            params = {"first": first, "max": max}
            if search:
                params["search"] = search
            
            groups = self.keycloak_admin.get_groups(params)
            logger.info(f"Retrieved {len(groups)} groups")
            return groups
        except Exception as e:
            logger.error(f"Failed to list groups: {str(e)}")
            raise KeycloakAdminError(f"Failed to list groups: {str(e)}")
    
    def delete_group(self, group_id: str) -> None:
        """
        Delete a group permanently.
        
        Args:
            group_id: Group ID
            
        Warning:
            This also deletes all subgroups!
            
        Example:
            client.delete_group("abc123...")
        """
        try:
            self.keycloak_admin.delete_group(group_id)
            logger.warning(f"DELETED group: {group_id}")
        except KeycloakDeleteError as e:
            logger.error(f"Failed to delete group {group_id}: {str(e)}")
            raise KeycloakAdminError(f"Failed to delete group: {str(e)}")
    
    # ==================== USER-GROUP MEMBERSHIP ====================
    
    def add_user_to_group(self, user_id: str, group_id: str) -> None:
        """
        Add user to a group.
        
        Args:
            user_id: User ID
            group_id: Group ID
            
        Example:
            client.add_user_to_group(user_id, developers_group_id)
        """
        try:
            self.keycloak_admin.group_user_add(user_id, group_id)
            logger.info(f"Added user {user_id} to group {group_id}")
        except Exception as e:
            logger.error(f"Failed to add user to group: {str(e)}")
            raise KeycloakAdminError(f"Failed to add user to group: {str(e)}")
    
    def remove_user_from_group(self, user_id: str, group_id: str) -> None:
        """
        Remove user from a group.
        
        Args:
            user_id: User ID
            group_id: Group ID
        """
        try:
            self.keycloak_admin.group_user_remove(user_id, group_id)
            logger.info(f"Removed user {user_id} from group {group_id}")
        except Exception as e:
            logger.error(f"Failed to remove user from group: {str(e)}")
            raise KeycloakAdminError(f"Failed to remove user from group: {str(e)}")
    
    def get_user_groups(self, user_id: str) -> List[Dict]:
        """
        Get all groups a user belongs to.
        
        Args:
            user_id: User ID
            
        Returns:
            List of group dicts
            
        Example:
            groups = client.get_user_groups(user_id)
            for group in groups:
                print(f"User is in group: {group['name']}")
        """
        try:
            groups = self.keycloak_admin.get_user_groups(user_id)
            logger.debug(f"Retrieved {len(groups)} groups for user {user_id}")
            return groups
        except Exception as e:
            logger.error(f"Failed to get user groups: {str(e)}")
            raise KeycloakAdminError(f"Failed to get user groups: {str(e)}")
    
    def get_group_members(
        self,
        group_id: str,
        first: int = 0,
        max: int = 100
    ) -> List[Dict]:
        """
        Get all members of a group.
        
        Args:
            group_id: Group ID
            first: First result index
            max: Maximum results
            
        Returns:
            List of user dicts
            
        Example:
            members = client.get_group_members(group_id)
            for member in members:
                print(f"Member: {member['username']}")
        """
        try:
            params = {"first": first, "max": max}
            members = self.keycloak_admin.get_group_members(group_id, params)
            logger.debug(f"Retrieved {len(members)} members for group {group_id}")
            return members
        except Exception as e:
            logger.error(f"Failed to get group members: {str(e)}")
            raise KeycloakAdminError(f"Failed to get group members: {str(e)}")
    
    # ==================== SUBGROUP OPERATIONS ====================
    
    def get_subgroups(self, parent_group_id: str) -> List[Dict]:
        """
        Get all subgroups of a parent group.
        
        Args:
            parent_group_id: Parent group ID
            
        Returns:
            List of subgroup dicts
        """
        try:
            parent_group = self.get_group(parent_group_id)
            subgroups = parent_group.get('subGroups', [])
            logger.debug(f"Retrieved {len(subgroups)} subgroups for group {parent_group_id}")
            return subgroups
        except Exception as e:
            logger.error(f"Failed to get subgroups: {str(e)}")
            raise KeycloakAdminError(f"Failed to get subgroups: {str(e)}")
    
    def create_subgroup(
        self,
        parent_group_id: str,
        name: str,
        attributes: Optional[Dict] = None
    ) -> str:
        """
        Create a subgroup under a parent group.
        
        Args:
            parent_group_id: Parent group ID
            name: Subgroup name
            attributes: Custom attributes
            
        Returns:
            Subgroup ID
            
        Example:
            # Create "Backend" subgroup under "Engineering"
            backend_id = client.create_subgroup(
                engineering_group_id,
                "Backend"
            )
        """
        return self.create_group(name, parent_id=parent_group_id, attributes=attributes)
    
    # ==================== HELPER METHODS ====================
    
    def count_users(self) -> int:
        """Get total count of users"""
        try:
            count = self.keycloak_admin.users_count()
            logger.debug(f"Total users: {count}")
            return count
        except Exception as e:
            raise KeycloakAdminError(f"Failed to count users: {str(e)}")
    
    def count_groups(self) -> int:
        """Get total count of groups"""
        try:
            groups = self.list_groups(max=100000)  # Get all groups
            count = len(groups)
            logger.debug(f"Total groups: {count}")
            return count
        except Exception as e:
            raise KeycloakAdminError(f"Failed to count groups: {str(e)}")
    
    def user_has_otp_configured(self, user_id: str) -> bool:
        """
        Check if a user has OTP/2FA configured in Keycloak.
        
        Args:
            user_id: User ID (UUID)
            
        Returns:
            True if user has OTP configured, False otherwise
            
        Example:
            has_otp = client.user_has_otp_configured(user_id)
            if has_otp:
                print("User has OTP enabled")
        """
        try:
            # Get user's credentials
            credentials = self.keycloak_admin.get_credentials(user_id)
            
            # Check if user has OTP credential configured
            for credential in credentials:
                if credential.get('type') == 'otp':
                    logger.debug(f"User {user_id} has OTP configured")
                    return True
            
            logger.debug(f"User {user_id} does NOT have OTP configured")
            return False
            
        except Exception as e:
            logger.error(f"Failed to check OTP status for user {user_id}: {str(e)}")
            # Default to False if we can't determine
            return False

    def get_sessions(self, user_id):
        return self.keycloak_admin.get_sessions(user_id=user_id)
    
    def kill_session(self,session_id:str):
        params_path = {"realm_name":self.keycloak_admin.connection.realm_name ,"session_id": session_id}
        URL_ADMIN_KILL_USER_SESSION = "admin/realms/{realm_name}/sessions/{session_id}"
        data_raw = self.keycloak_admin.connection.raw_delete(URL_ADMIN_KILL_USER_SESSION.format(**params_path))
        return raise_error_from_response(data_raw, KeycloakDeleteError, expected_codes=[204])