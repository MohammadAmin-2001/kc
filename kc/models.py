from django.db import models
from django.contrib.auth import get_user_model
from django.utils.translation import gettext_lazy as _
# Create your models here.

User = get_user_model()

class KeycloakProfile(models.Model):
    keycloak_id = models.UUIDField(
        unique=True,
        db_index=True,
        verbose_name=_("Keycloak ID"),
        help_text=_("Keycloak subject identifier (sub claim)")
    )

    username = models.CharField(
        max_length=255,
        db_index=True,
        verbose_name=_("Keycloak Username"),
        help_text=_("Username from Keycloak (preferred_username)")
    )
    user = models.OneToOneField(
        to=User,
        on_delete=models.CASCADE,
        related_name="keycloak_profile",
        verbose_name=_("Django User"),
        help_text=_("Associated Django user account")
    )
    last_login = models.DateTimeField(
        auto_now=True,
        verbose_name=_("Last Login")
    )
    class Meta:
        verbose_name = _("Keycloak Profile")
        verbose_name_plural = _("Keycloak Profiles")
        ordering = ['-last_login']
        indexes = [
            models.Index(fields=['keycloak_id']),
            models.Index(fields=['username']),
        ]
        
    def __str__(self):
        return f"{self.username} : {self.keycloak_id}"
    

