"""
Configuration Celery pour Isoko Hub
"""
import os
from celery import Celery

# Définir les options Django par défaut
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

app = Celery('isoko_hub')

# Charger les paramètres depuis Django settings
app.config_from_object('django.conf:settings', namespace='CELERY')

# Auto-découvrir les tâches dans toutes les applications
app.autodiscover_tasks()

@app.task(bind=True, ignore_result=True)
def debug_task(self):
    """Tâche de debug pour vérifier Celery"""
    print(f'Request: {self.request!r}')
