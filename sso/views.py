# myapp/views.py

from django.http import JsonResponse
from rest_framework.decorators import api_view, permission_classes
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.views.decorators.csrf import csrf_exempt
from .models import SSO_Profile
import requests
import json

# Import your SSO/KeycloakSSO classes.
# Assume you placed them in myapp/sso.py
from sso.utils.base import *

User = get_user_model()

# Instantiate the KeycloakSSO client once, using settings from settings.py
keycloak = KeycloakSSO()
# Optionally configure scopes, e.g.:
keycloak.configure(scopes="openid email profile")


@csrf_exempt
def grant_login(request):
    data = json.loads(request.body)
    username = data.get("username")
    password = data.get("password")


    tokens = keycloak.direct_login(username=username,password=password)
    access_token = tokens.get("access_token")
    if not access_token:
        messages.error(request, "No access token received.")

    # 3. Use the access token to fetch user info from Keycloak
    try:
        user_info = keycloak.get_user_info(access_token)
    except requests.HTTPError:
        messages.error(request, "Failed to fetch user info.")

    # At this point, 'user_info' is a dict containing Keycloak’s claims,
    # e.g. { "sub": "...", "email": "...", "preferred_username": "...", ... }

    # 4. (Minimal) Example: use 'sub' or 'email' to lookup or create a Django user
    kc_sub = user_info.get("sub")
    username = user_info.get("preferred_username",None)
    

    if not kc_sub or not username:
        messages.error(request, "Incomplete user info from SSO.")
        # Try to find an existing Django user with this Keycloak 'sub' stored in profile,
    # or fall back to finding by email. This is just one possible approach.

    try:
        # If you stored Keycloak 'sub' in a custom user field, filter on that:
        user = SSO_Profile.objects.get(sso_id=kc_sub).user
    except SSO_Profile.DoesNotExist:
        # No matching profile. Try by email:
        try:
            user = User.objects.get(username=username)
            user.set_unusable_password()
            user.save()
            SSO_Profile.objects.create(sso_id=kc_sub,username=username,user=user)
        except User.DoesNotExist:
            # Create a new Django user (NOTE: you must have a place to store kc_sub)
            user = User(
                username=username,
            )
            user.set_unusable_password()
            user.save()
            
            # If you have a one‐to‐one Profile model to store extra info:
            SSO_Profile.objects.create(sso_id=kc_sub,username=username,user=user)

    return JsonResponse(tokens)  # or wherever you want to send the user


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def logout(request):
    
    data = json.loads(request.body)
    refresh_token = data.get("refresh_token")
    keycloak.logout(refresh_token=refresh_token)
    return JsonResponse({"response":"ok"})
    