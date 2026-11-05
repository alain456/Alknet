# Guide de Monitoring - Isoko Hub

## 📊 Vue d'ensemble

Isoko Hub utilise deux outils de monitoring :

1. **Sentry** - Tracking d'erreurs et performance
2. **Prometheus + Grafana** - Métriques business et techniques

## 🔧 Installation

### 1. Dépendances

```bash
pip install -r requirements-monitoring.txt
```

### 2. Configuration Sentry

Dans `.env` :

```bash
SENTRY_DSN=https://your-dsn@sentry.io/project-id
SENTRY_ENVIRONMENT=production  # ou staging/development
```

### 3. Démarrer Prometheus + Grafana

```bash
# Avec Docker Compose
docker compose --profile monitoring up -d

# Prometheus UI : http://localhost:9090
# Grafana UI : http://localhost:3001 (admin/admin)
```

## 📈 Métriques Prometheus

### Métriques business

| Métrique | Type | Labels | Description |
|----------|------|--------|-------------|
| `isoko_appointments_created_total` | Counter | hospital, status | Total des RDV créés |
| `isoko_payments_processed_total` | Counter | provider, status | Total des paiements |
| `isoko_user_registrations_total` | Counter | role | Inscriptions utilisateurs |
| `isoko_business_registrations_total` | Counter | category | Inscriptions entreprises |

### Métriques techniques

| Métrique | Type | Labels | Description |
|----------|------|--------|-------------|
| `isoko_appointment_booking_duration_seconds` | Histogram | hospital | Durée création RDV |
| `isoko_api_request_duration_seconds` | Histogram | endpoint, method | Latence API |
| `isoko_active_users` | Gauge | - | Utilisateurs actifs (24h) |
| `isoko_active_appointments_today` | Gauge | hospital | RDV actifs aujourd'hui |
| `isoko_pending_payments` | Gauge | provider | Paiements en attente |

### Métriques Django par défaut

Prometheus Django integration expose automatiquement :

- `django_http_requests_total_by_method` - Requêtes HTTP par méthode
- `django_http_requests_latency_total_by_view` - Latence par vue
- `django_model_inserts_total` - Inserts DB
- `django_model_updates_total` - Updates DB
- `django_db_connections_total` - Connexions DB

## 🚨 Sentry

### Activation automatique

Si `SENTRY_DSN` est configuré, Sentry s'active automatiquement dans `settings.py` :

```python
if SENTRY_DSN:
    sentry_sdk.init(
        dsn=SENTRY_DSN,
        environment=SENTRY_ENVIRONMENT,
        integrations=[DjangoIntegration(), CeleryIntegration()],
        traces_sample_rate=0.05,  # 5% des requêtes tracées
        profiles_sample_rate=0.05,  # 5% profiling
        send_default_pii=False,  # Pas de données PII
    )
```

### Configuration avancée

```python
# Dans config/settings.py
sentry_sdk.init(
    dsn=SENTRY_DSN,
    environment=SENTRY_ENVIRONMENT,
    release='1.0.0',  # Version de l'app
    integrations=[
        DjangoIntegration(),
        CeleryIntegration(),
    ],
    traces_sample_rate=0.05,
    profiles_sample_rate=0.05,
    send_default_pii=False,
    before_send_transaction=lambda event, hint: None if DEBUG else event,
    # Filtres pour exclure certaines erreurs
    ignore_errors=[Http404, PermissionDenied],
)
```

### Utilisation dans le code

```python
import sentry_sdk

# Capturer une exception manuellement
try:
    risky_operation()
except Exception as e:
    sentry_sdk.capture_exception(e)

# Envoyer un message
sentry_sdk.capture_message("Something important happened")

# Ajouter du contexte
sentry_sdk.set_context("appointment", {
    "id": appointment.id,
    "hospital": appointment.hospital.name,
})

# Ajouter des tags
sentry_sdk.set_tag("feature", "appointment_booking")
```

## 📊 Dashboard Grafana

### Créer un dashboard

1. Connectez-vous à Grafana : http://localhost:3001
2. Add → Import dashboard
3. Configuration : Prometheus comme datasource

### Exemples de requêtes

```promql
# RDV créés par heure
rate(isoko_appointments_created_total[5m])

# Latence API p95
histogram_quantile(0.95, rate(isoko_api_request_duration_seconds_bucket[5m]))

# Paiements en attente
isoko_pending_payments

# Requêtes HTTP par endpoint
topk(10, sum(rate(django_http_requests_total_by_method[5m])) by (view))
```

## 🔔 Alertes

### Alertes Prometheus

Créez des règles dans `deploy/prometheus/alerts.yml` :

```yaml
groups:
  - name: isoko_alerts
    rules:
      - alert: HighErrorRate
        expr: rate(django_http_requests_total{status=~"5.."}[5m]) > 0.05
        for: 5m
        annotations:
          summary: "Taux d'erreur élevé"
          description: "Taux d'erreur > 5% sur 5 minutes"

      - alert: PendingPaymentsTooHigh
        expr: isoko_pending_payments > 100
        for: 10m
        annotations:
          summary: "Trop de paiements en attente"
```

### Alertes Sentry

Configurez des alertes dans Sentry :

1. Settings → Alerts → New Alert Rule
2. Conditions : Error rate > X%
3. Actions : Slack, Email, PagerDuty

## 📱 Monitoring local

### Vérifier les métriques

```bash
# Endpoint Prometheus
curl http://localhost:8000/metrics/

# Vérifier la connexion Sentry
curl http://localhost:8000/health/
```

### Debugging

```bash
# Voir les logs Docker
docker compose logs -f web

# Voir les logs Prometheus
docker compose logs -f prometheus

# Voir les logs Grafana
docker compose logs -f grafana
```

## 🎯 Bonnes pratiques

1. **Ne pas envoyer de PII** : `send_default_pii=False`
2. **Sampling en production** : 5-10% pour performance
3. **Exclure les erreurs 404** de Sentry (bruit)
4. **Taguer les métriques** avec contexte business
5. **Dashboard par module** : Hôpital, Hôtel, Commerce
6. **Alertes actionnables** : Chaque alerte doit avoir une action claire

## 📚 Ressources

- [Sentry Django docs](https://docs.sentry.io/platforms/python/guides/django/)
- [Prometheus Python client](https://github.com/prometheus/client_python)
- [Grafana docs](https://grafana.com/docs/)
- [Django Prometheus integration](https://github.com/korfuri/django-prometheus)
