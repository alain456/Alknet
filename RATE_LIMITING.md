# Guide de Rate Limiting - Isoko Hub

## 📋 Vue d'ensemble

Le rate limiting protège l'API contre les abus et assure une stabilité optimale.

## 🚀 Classes de Throttling

### Classes disponibles

| Classe | Usage | Rate |
|--------|-------|------|
| `SoftAnonRateThrottle` | Utilisateurs anonymes (DEBUG désactivé) | 120/min |
| `SoftUserRateThrottle` | Utilisateurs authentifiés (DEBUG désactivé) | 600/min |
| `LoginRateThrottle` | Tentatives de login | 5/min |
| `AppointmentCreateThrottle` | Création de rendez-vous | 20/hour |
| `BusinessRegistrationThrottle` | Inscription entreprises | 3/hour |
| `ServicesPublicThrottle` | Endpoints publics services | 30/min |
| `BurundiPayThrottle` | Endpoints de paiement | 10/min |
| `UserRoleBasedThrottle` | Basé sur le rôle utilisateur | Variable |

## 💡 Utilisation

### Dans les vues

```python
from rest_framework import viewsets
from config.throttling import LoginRateThrottle, AppointmentCreateThrottle

class LoginView(APIView):
    throttle_classes = [LoginRateThrottle]

    def post(self, request):
        # Login logic
        pass

class AppointmentViewSet(viewsets.ModelViewSet):
    throttle_classes = [AppointmentCreateThrottle]
    # ...
```

### Throttle par action

```python
class BusinessViewSet(viewsets.ModelViewSet):
    throttle_classes = []

    def create(self, request):
        # Pas de throttle pour la création par défaut
        pass

    @action(detail=False, methods=['post'], throttle_classes=[BusinessRegistrationThrottle])
    def register(self, request):
        # Throttle spécifique pour l'inscription
        pass
```

### Throttle avec scope

```python
from config.throttling import ServicesPublicThrottle

class PublicServiceListView(ListAPIView):
    throttle_classes = [ServicesPublicThrottle]
    throttle_scope = 'services_public'
```

## 🎯 Configuration

### Settings Django

```python
REST_FRAMEWORK = {
    'DEFAULT_THROTTLE_CLASSES': [
        'config.throttling.SoftAnonRateThrottle',
        'config.throttling.SoftUserRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': '120/min',
        'user': '600/min',
        'auth_login': '5/min',
        'education_public': '30/min',
        'services_public': '30/min',
        'appointment_create': '20/hour',
        'business_registration': '3/hour',
        'burundipay': '10/min',
    },
}
```

### Variables d'environnement

```bash
# .env
THROTTLE_ANON=120/min
THROTTLE_USER=600/min
THROTTLE_SERVICES_PUBLIC=30/min
```

## 📊 Rates Recommandés

### Par endpoint

| Endpoint | Rate | Raison |
|----------|------|--------|
| Login | 5/min | Prévenir brute force |
| Register | 3/hour | Limiter spam |
| Appointment create | 20/hour | Empirer abus |
| Business registration | 3/hour | Limiter spam |
| Payments | 10/min | Sécurité financière |
| Public APIs | 30/min | Équité entre utilisateurs |

### Par rôle

| Rôle | Rate | Raison |
|------|------|--------|
| SUPER_ADMIN | 2000/hour | Besoin opérationnel |
| PLATFORM_FINANCE | 1000/hour | Traitements batch |
| BUSINESS_OWNER | 500/hour | Gestion quotidienne |
| PROFESSIONAL | 300/hour | Workflow normal |
| CUSTOMER | 200/hour | Usage standard |

## 🔍 Monitoring

### Métriques à surveiller

- Requêtes throttled (429)
- IPs bloquées
- Users bloqués
- Rate d'utilisation par endpoint

### Logging

```python
# Dans config/throttling.py
class CustomThrottle(AnonRateThrottle):
    def throttle_failure(self):
        from accounts.services import log_audit_event
        log_audit_event(
            user=None,
            action='rate_limit_exceeded',
            resource_type='api',
            resource_id=self.get_cache_key(self.request, self.view),
            metadata={
                'ip': self.get_ident(self.request),
                'path': self.request.path,
            }
        )
        super().throttle_failure()
```

## 🧪 Testing

### Test de throttling

```python
from django.test import TestCase
from rest_framework.test import APIClient

class RateLimitingTest(TestCase):
    def test_login_throttle(self):
        client = APIClient()
        for i in range(6):  # 6 tentatives (limite 5)
            response = client.post('/api/v1/accounts/login/', {
                'email': 'test@example.com',
                'password': 'wrong',
            })
            if i < 5:
                self.assertEqual(response.status_code, 400)
            else:
                self.assertEqual(response.status_code, 429)
```

## 🎯 Meilleures pratiques

1. **Throttle par IP pour endpoints publics** (login, register)
2. **Throttle par user pour endpoints authentifiés**
3. **Throttle par rôle pour les rates variables**
4. **Throttle par action pour les opérations sensibles**
5. **Désactiver en DEBUG** pour le développement
6. **Logs des throttles** pour détecter les abus

## 📚 Ressources

- [DRF Throttling docs](https://www.django-rest-framework.org/api-guide/throttling/)
- [Rate limiting best practices](https://cloud.google.com/architecture/rate-limiting-strategies-techniques)
