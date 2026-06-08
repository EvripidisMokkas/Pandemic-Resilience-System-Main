from django.apps import AppConfig


class MerchantConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'merchant'
    verbose_name = 'Merchant Portal'
    
    def ready(self):
        # Import signal handlers to register them
        import merchant.signals
