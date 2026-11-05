# Guide d'Audit Logging - Isoko Hub

## 📋 Vue d'ensemble

Le système d'audit logging trace toutes les actions sensibles sur la plateforme pour la conformité, la sécurité et l'investigation.

## 🗄️ Modèle AuditLog

### Champs

| Champ | Type | Description |
|-------|------|-------------|
| `id` | UUID | Identifiant unique |
| `user` | ForeignKey | Utilisateur (nullable pour anonymes) |
| `user_email` | Char | Email de l'utilisateur |
| `user_role` | Char | Rôle de l'utilisateur |
| `action` | Char | Action effectuée (ex: 'login', 'appointment_create') |
| `resource` | Char | Ressource ciblée (ex: 'appointment:123') |
| `ip_address` | Char | Adresse IP |
| `user_agent` | Text | User agent du navigateur |
| `status` | Char | SUCCESS / FAILED / WARNING |
| `details` | JSON | Métadonnées additionnelles |
| `created_at` | DateTime | Timestamp de l'action |

## 💡 Utilisation

### Via la fonction service

```python
from accounts.services import log_audit_event

# Log une action
log_audit_event(
    user=request.user,
    action='appointment_create',
    resource_type='appointment',
    resource_id=appointment.id,
    metadata={
        'hospital_id': appointment.hospital.id,
        'doctor_id': appointment.doctor.id,
    }
)
```

### Via le modèle directement

```python
from accounts.models import AuditLog

AuditLog.objects.create(
    user=request.user,
    user_email=request.user.email,
    user_role=request.user.role,
    action='patient_record_viewed',
    resource=f'patient:{patient_id}',
    ip_address=get_client_ip(request),
    user_agent=request.META.get('HTTP_USER_AGENT', ''),
    status='SUCCESS',
    details={
        'patient_id': patient_id,
        'hospital_id': hospital_id,
    }
)
```

## 🎯 Actions à Logger

### Actions recommandées

| Action | Quand logger | Métadonnées |
|--------|--------------|-------------|
| `login` | Connexion réussie | IP, user_agent |
| `login_failed` | Échec de connexion | IP, reason |
| `logout` | Déconnexion | - |
| `appointment_create` | Création RDV | hospital_id, doctor_id |
| `appointment_cancel` | Annulation RDV | appointment_id, reason |
| `patient_record_viewed` | Vue dossier médical | patient_id, hospital_id |
| `lab_result_viewed` | Vue résultat labo | result_id, patient_id |
| `invoice_created` | Création facture | invoice_id, amount |
| `payment_processed` | Paiement traité | payment_id, amount, provider |
| `business_registration` | Inscription entreprise | business_id, category |
| `role_changed` | Changement de rôle | user_id, old_role, new_role |
| `permission_granted` | Octroi permission | user_id, permission |
| `data_export` | Export de données | resource_type, record_count |

### Actions sensibles (OBLIGATOIRES)

- Accès aux dossiers médicaux
- Accès aux résultats labo
- Modifications de factures
- Changements de rôles
- Export de données
- Suppression de données

## 🔍 Middleware d'Audit Automatique

### Créer un middleware pour logger toutes les requêtes

```python
# config/audit_middleware.py
from accounts.services import log_audit_event

class AuditLoggingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        # Logger les actions sensibles
        if self.should_log(request, response):
            log_audit_event(
                user=request.user if request.user.is_authenticated else None,
                action=f'{request.method}_{request.path}',
                resource_type='api',
                metadata={
                    'method': request.method,
                    'path': request.path,
                    'status_code': response.status_code,
                }
            )

        return response

    def should_log(self, request, response):
        # Logger seulement les endpoints sensibles
        sensitive_paths = [
            '/api/v1/hospital/patients/',
            '/api/v1/hospital/medical-records/',
            '/api/v1/hospital/lab-results/',
            '/api/v1/hospital/invoices/',
        ]
        return any(request.path.startswith(path) for path in sensitive_paths)
```

## 📊 Monitoring des Audits

### Requêtes utiles

```python
# Actions d'un utilisateur
logs = AuditLog.objects.filter(user=user).order_by('-created_at')

# Actions sur une ressource
logs = AuditLog.objects.filter(resource=f'appointment:{appointment_id}')

# Échecs de login
logs = AuditLog.objects.filter(action='login_failed', status='FAILED')

# Activité suspecte (beaucoup d'échecs)
from django.db.models import Count
suspicious_ips = AuditLog.objects.filter(
    action='login_failed',
    status='FAILED'
).values('ip_address').annotate(
    count=Count('id')
).filter(count__gt=10)

# Activité par rôle
from django.db.models import Count
activity_by_role = AuditLog.objects.values('user_role').annotate(
    count=Count('id')
).order_by('-count')
```

## 🧪 Testing

### Test d'audit logging

```python
from django.test import TestCase
from accounts.models import AuditLog
from accounts.services import log_audit_event

class AuditLogTest(TestCase):
    def test_log_audit_event(self):
        log_audit_event(
            user=self.user,
            action='test_action',
            resource_type='test',
            resource_id='123',
        )

        logs = AuditLog.objects.filter(action='test_action')
        self.assertEqual(logs.count(), 1)
        self.assertEqual(logs.first().user, self.user)
```

## 🎯 Meilleures pratiques

1. **Logger toutes les actions sensibles** (dossiers médicaux, paiements)
2. **Inclure le contexte** (hospital_id, patient_id, etc.)
3. **Logger les échecs** (login, validation)
4. **Logs asynchrones** (Celery pour les writes)
5. **Rétention** : 90 jours minimum (conformité)
6. **Indexes** : sur user, action, created_at
7. **Pas de PII non nécessaire** (ex: password, token)

## 📚 Ressources

- [Django audit logging best practices](https://docs.djangoproject.com/en/5.2/topics/logging/)
- [GDPR audit logging requirements](https://gdpr.eu/audit-logging/)
