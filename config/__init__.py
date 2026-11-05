# Importer Celery app pour s'assurer qu'il est chargé au démarrage
from .celery import app as celery_app

__all__ = ('celery_app',)
