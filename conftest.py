"""
Configuration pytest pour Django
"""
import os
import sys

# Ajouter le répertoire racine au path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Configurer Django pour les tests
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
os.environ.setdefault('DEBUG', '1')

# Importer les fixtures
import pytest

@pytest.fixture
def api_client():
    """
    Client API DRF pour les tests
    """
    from rest_framework.test import APIClient
    return APIClient()
