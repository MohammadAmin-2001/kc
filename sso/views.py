from rest_framework.views import APIView
from rest_framework import status
from requests.exceptions import HTTPError
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from jwt.exceptions import ExpiredSignatureError, DecodeError
from django.contrib.auth import get_user_model
from .models import SSO_Profile
from sso.utils.base import KeycloakSSO  # Your KeycloakSSO instance
from os import getenv

# Import your SSO/KeycloakSSO classes.
# Assume you placed them in myapp/sso.py
from sso.utils.base import *

User = get_user_model()

# Instantiate the KeycloakSSO client once, using settings from settings.py
keycloak = KeycloakSSO()
# Optionally configure scopes, e.g.:
keycloak.configure(scopes=getenv("KC_SCOPES","openid email profile"))


class GrantLoginView(APIView):
    permission_classes = [AllowAny]
    
    def post(self, request):
        data = request.data
        username = data.get("username")
        password = data.get("password")

        if not username or not password:
            return Response({"error": "Username and password are required."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            tokens = keycloak.direct_login(username=username, password=password)
            access_token = tokens.get("access_token")
            if not access_token:
                return Response({"error": "Access token not received."}, status=status.HTTP_401_UNAUTHORIZED)
        except Exception as e:
            return Response({"error": f"Keycloak login failed: {str(e)}"}, status=status.HTTP_401_UNAUTHORIZED)

        # 3. Use the access token to fetch user info from Keycloak
        try:
            user_info = keycloak.get_user_info(access_token)
        except HTTPError:
            return Response({"error": "Failed to fetch user info from Keycloak."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        except Exception as e:
            return Response({"error": f"Unexpected error during user info retrieval: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        kc_sub = user_info.get("sub")
        username = user_info.get("preferred_username")

        if not kc_sub or not username:
            return Response({"error": "Incomplete user info from SSO."}, status=status.HTTP_400_BAD_REQUEST)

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

        return Response(tokens, status=status.HTTP_200_OK)

class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get("refresh_token")

        if not refresh_token:
            return Response(
                {"error": "refresh_token is required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            keycloak.logout(refresh_token=refresh_token)
            return Response({"response": "ok"}, status=status.HTTP_200_OK)

        except HTTPError as e:
            return Response(
                {"error": f"Keycloak logout HTTP error: {str(e)}"},
                status=status.HTTP_502_BAD_GATEWAY
            )

        except Exception as e:
            return Response(
                {"error": f"Logout failed: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
            
class InfoView(APIView):
    permission_classes = [IsAuthenticated]
    keycloak  = KeycloakSSO()

    def get(self, request):
        access_token = request.auth

        try:
            groups = keycloak.decode_token(token=access_token, expected_audience="account")
            data = groups[0] if groups else []
            return Response(
                {"error": f"group: {data}"},
                status=status.HTTP_200_OK
            )
        except ExpiredSignatureError as e:
            return Response(
                {"error": f"Keycloak Info error: {str(e)}"},
                status=status.HTTP_502_BAD_GATEWAY
            )
        except DecodeError as e:
            return Response(
                {"error": f"Keycloak Info error: {str(e)}"},
                status=status.HTTP_502_BAD_GATEWAY
            )