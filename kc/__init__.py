"""
Replace Django's default admin site with our custom KeycloakAdminSite.
This must happen during import time so other apps use the custom admin.
"""
from django.contrib import admin
from kc.admin.sites import keycloak_admin_site

# Replace the default admin site with our custom one
admin.site = keycloak_admin_site
admin.sites.site = keycloak_admin_site

# Set as default app config
default_app_config = 'kc.apps.KcConfig'