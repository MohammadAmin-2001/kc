from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from jwt.exceptions import ExpiredSignatureError, DecodeError
from django.contrib.auth import get_user_model
from sso.utils.base import KeycloakSSO  # Your KeycloakSSO instance
from django.utils.translation import gettext_lazy as _
import requests
from os import getenv
from .models import SSO_Profile 

keycloak  = KeycloakSSO()


class KeycloakAuthentication(BaseAuthentication):
    """
    DRF authentication class that validates Keycloak access tokens.
    Authorization: Bearer 401f7ac837da42b97f613d789819ff93537bee6
    """
    keyword = 'Bearer'
    model = None
    
    def get_model(self):
        if self.model is not None:
            return self.model
        return get_user_model()
    
    def get_authorization_header(self,request) -> str:

        auth_header = request.headers.get("Authorization")
        return auth_header

    def authenticate(self, request):
        try :
            auth = self.get_authorization_header(request=request).split()
        except AttributeError as e:
            return None
        
        if not auth or auth[0].lower() != self.keyword.lower():
            return None
        
        if len(auth) == 1:
            msg = _('Invalid token header. No credentials provided.')
            raise AuthenticationFailed(msg)
        elif len(auth) > 2:
            msg = _('Invalid token header. Token string should not contain spaces.')
            raise AuthenticationFailed(msg)
        token = auth[1]
        try:
            roles = keycloak.decode_token(token=token, expected_audience="account")
        except ExpiredSignatureError as e:
               raise AuthenticationFailed(e)
        except DecodeError as e:
            raise AuthenticationFailed(e)
        
        group_name = getenv("KC_GROUP_NAME",None)
        if group_name is None:
            raise AuthenticationFailed(f"You must set group_name for this client. for more info please read doc for install sso service.")
        if not group_name in roles:
            raise AuthenticationFailed(f"Access denied, {group_name} ")
            
        try:
            user_info = keycloak.get_user_info(token)
        except requests.HTTPError:
            raise AuthenticationFailed("Invalid or expired token")

        username = user_info.get("preferred_username", None)
        kc_sub = user_info.get("sub", None)
        
        if not (username or kc_sub):
            raise AuthenticationFailed("Incomplete user info from SSO.")
        
        User = self.get_model()
        # Try to find or create the user
        try:
            user = SSO_Profile.objects.get(sso_id=kc_sub).user
        except SSO_Profile.DoesNotExist:
            try:
                user = User.objects.get(username=username)
                user.set_unusable_password()
                user.save()
                SSO_Profile.objects.create(sso_id=kc_sub, username=username, user=user)
            except User.DoesNotExist:
                user = User(username=username)
                user.set_unusable_password()
                user.save()
                SSO_Profile.objects.create(sso_id=kc_sub, username=username, user=user)

        return (user,None)
