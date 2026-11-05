# Guide de tests et CI/CD - Isoko Hub

## 📋 Vue d'ensemble

Ce guide décrit la configuration des tests automatisés, linting, type checking et le pipeline CI/CD pour Isoko Hub.

## 🛠️ Outils configurés

### Backend (Python/Django)

| Outil | Usage | Commande |
|-------|-------|----------|
| **pytest** | Framework de tests | `pytest` |
| **pytest-cov** | Coverage des tests | `pytest --cov` |
| **ruff** | Linting ultra-rapide | `ruff check .` |
| **ruff format** | Formatting | `ruff format .` |
| **mypy** | Type checking | `mypy .` |
| **pip-audit** | Audit sécurité | `pip-audit` |

### Frontend (React/TypeScript)

| Outil | Usage | Commande |
|-------|-------|----------|
| **oxlint** | Linting JavaScript/TypeScript | `npm run lint` |
| **Vite** | Build & dev server | `npm run build` |

## 🚀 Utilisation locale

### Installation des dépendances de développement

```bash
# Activer l'environnement virtuel
source venv/bin/activate

# Installer les dépendances dev
pip install -r requirements-dev.txt
```

### Script de développement

Un script helper est disponible dans `scripts/dev.sh` :

```bash
# Linter le code
./scripts/dev.sh lint

# Formatter le code
./scripts/dev.sh format

# Type checking
./scripts/dev.sh typecheck

# Tests unitaires
./scripts/dev.sh test-unit

# Tests d'intégration
./scripts/dev.sh test-integration

# Tous les tests avec coverage
./scripts/dev.sh test-all

# Tests rapides (CI)
./scripts/dev.sh test-ci

# Vérifier les migrations
./scripts/dev.sh migrate-check

# Audit de sécurité
./scripts/dev.sh security

# Full CI check (tout)
./scripts/dev.sh ci-check
```

### Commandes directes

```bash
# Linter
ruff check .
ruff format --check .

# Formatter
ruff format .

# Type checking
mypy .

# Tests
pytest                           # Tous les tests
pytest -m "not slow"              # Exclure les tests lents
pytest -m integration             # Tests d'intégration uniquement
pytest --cov=. --cov-report=html # Avec coverage HTML

# Tests spécifiques
pytest accounts/tests.py          # Module spécifique
pytest accounts/tests.py::AccountsAuthTests::test_register_customer  # Test spécifique
```

## 📝 Écrire des tests

### Structure des tests

```python
# accounts/tests.py
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status

class AccountsAuthTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_register_customer(self):
        response = self.client.post('/api/v1/accounts/register/', {
            'email': 'test@example.com',
            'password': 'SecurePass123!',
        })
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
```

### Fixtures pytest

```python
# conftest.py
import pytest
from rest_framework.test import APIClient

@pytest.fixture
def api_client():
    return APIClient()

@pytest.fixture
def authenticated_user(api_client):
    # Créer et authentifier un utilisateur
    user = User.objects.create_user(email='test@example.com', password='pass')
    api_client.force_authenticate(user=user)
    return user

# Utilisation
def test_authenticated_request(api_client, authenticated_user):
    response = api_client.get('/api/v1/accounts/profile/')
    assert response.status_code == 200
```

### Marqueurs de tests

```python
import pytest

@pytest.mark.slow
def test_slow_operation():
    # Test lent (ex: appel API externe)
    pass

@pytest.mark.integration
def test_integration():
    # Test d'intégration
    pass

@pytest.mark.unit
def test_unit():
    # Test unitaire
    pass
```

## 🔄 Pipeline CI/CD

### Workflow GitHub Actions

Le fichier `.github/workflows/ci-cd.yml` définit le pipeline :

#### Jobs

1. **lint** - Linting et formatting
   - Ruff check
   - Ruff format check
   - mypy type checking

2. **test-backend** - Tests backend
   - Migrations
   - pytest avec coverage
   - Upload coverage Codecov

3. **test-frontend** - Tests frontend
   - oxlint
   - Build frontend
   - Upload artifacts

4. **security** - Audit sécurité
   - pip-audit
   - npm audit

5. **build** - Build Docker (main branch only)
   - Build & push backend image
   - Build & push frontend image

### Déclenchement

- Sur push vers `main` ou `develop`
- Sur pull request vers `main` ou `develop`

### Secrets GitHub (à configurer)

```
DOCKER_USERNAME      # Docker Hub username
DOCKER_PASSWORD      # Docker Hub password/token
CODECOV_TOKEN        # Codecov token (optionnel)
```

## 📊 Coverage

### Configuration

Le coverage minimum est configuré à 70% dans `pytest.ini` :

```ini
[pytest]
addopts =
    --cov=.
    --cov-report=term-missing
    --cov-report=html
    --cov-fail-under=70
```

### Rapports

- Terminal : `pytest --cov`
- HTML : `pytest --cov-report=html` → voir `htmlcov/index.html`
- XML : `pytest --cov-report=xml` (pour CI)

### Exclure du coverage

```python
# Dans le code
# pragma: no cover

def example():
    if False:  # pragma: no cover
        pass
```

## 🔍 Linting

### Ruff

Configuration dans `ruff.toml` :

- Line length : 100 caractères
- Python version : 3.13
- Sélection de règles : E, W, F, I, B, C4, UP, ARG, SIM, TCH

Ignorer un avertissement :

```python
# ruff: noqa
def example():  # ruff: noqa: E501
    pass
```

### mypy

Configuration dans `mypy.ini` :

- Mode strict activé
- Plugins Django et DRF
- Ignorer les imports manquants pour certaines librairies

Ignorer une erreur :

```python
def example(x: int) -> int:  # type: ignore
    return x
```

## 🧪 Stratégie de tests

### Pyramide de tests

```
       /\
      /  \  Tests E2E (manuel/automatisé)
     /____\
    /      \ Tests d'intégration
   /________\
  /          \ Tests unitaires (majorité)
 /____________\
```

### Recommandations

1. **Tests unitaires** : 70-80% des tests
   - Rapides (< 100ms)
   - Isolés (pas de DB externe)
   - Testent une fonction/classe

2. **Tests d'intégration** : 15-20%
   - Plus lents
   - Testent interaction entre composants
   - DB de test (SQLite)

3. **Tests E2E** : 5-10%
   - Lents
   - Scénarios utilisateur complets
   - Playwright/Cypress (à ajouter)

### Coverage cible

- Global : 70%
- Code critique (auth, payments) : 90%+
- Views/serializers : 80%+
- Models : 85%+

## 🐛 Debugging des tests

```bash
# Mode verbose
pytest -vv

# Stopper au premier échec
pytest -x

# Arrêter sur erreur dans pdb
pytest --pdb

# Afficher les print statements
pytest -s

# Exécuter le dernier test échoué
pytest --lf

# Exécuter les tests marqués comme slow
pytest -m slow
```

## 📚 Ressources

- [pytest documentation](https://docs.pytest.org/)
- [Ruff documentation](https://docs.astral.sh/ruff/)
- [mypy documentation](https://mypy.readthedocs.io/)
- [GitHub Actions documentation](https://docs.github.com/actions)
