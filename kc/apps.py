from django.apps import AppConfig


class KcConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'kc'
    
    def ready(self):
        pass

