from django.db import models
from django.contrib.auth import get_user_model
# Create your models here.

User=get_user_model()

class SSO_Profile(models.Model):
    sso_id = models.UUIDField(unique=True,blank=True,null=True)
    username = models.CharField(max_length=255)
    user = models.OneToOneField(to=User,on_delete=models.CASCADE,related_name="profile")