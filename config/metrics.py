"""
Métriques Prometheus personnalisées pour Isoko Hub
"""
from prometheus_client import Counter, Histogram, Gauge, Info, CONTENT_TYPE_LATEST
from prometheus_client.core import CollectorRegistry
from django.http import HttpResponse

# Activation des métriques Django par défaut
# Note: prometheus_django.setup() is not available in newer versions
# from prometheus_client import django as prometheus_django
# prometheus_django.setup()

# Compteurs business
appointments_created = Counter(
    'isoko_appointments_created_total',
    'Total des rendez-vous créés',
    ['hospital', 'status']
)

payments_processed = Counter(
    'isoko_payments_processed_total',
    'Total des paiements traités',
    ['provider', 'status']
)

user_registrations = Counter(
    'isoko_user_registrations_total',
    'Total des inscriptions utilisateurs',
    ['role']
)

business_registrations = Counter(
    'isoko_business_registrations_total',
    'Total des inscriptions entreprises',
    ['category']
)

# Histogrammes pour latence
appointment_booking_duration = Histogram(
    'isoko_appointment_booking_duration_seconds',
    'Durée de création de rendez-vous',
    ['hospital']
)

api_request_duration = Histogram(
    'isoko_api_request_duration_seconds',
    'Durée des requêtes API',
    ['endpoint', 'method']
)

# Gauges pour état système
active_users = Gauge(
    'isoko_active_users',
    'Nombre d\'utilisateurs actifs (24h)'
)

active_appointments_today = Gauge(
    'isoko_active_appointments_today',
    'Nombre de rendez-vous actifs aujourd\'hui',
    ['hospital']
)

pending_payments = Gauge(
    'isoko_pending_payments',
    'Nombre de paiements en attente',
    ['provider']
)

# Info pour version
app_info = Info('isoko_app_info', 'Information sur l\'application')
app_info.info({
    'version': '1.0.0',
    'environment': 'production',
})

# Compteur pour les erreurs API
api_errors = Counter(
    'isoko_api_errors_total',
    'Total des erreurs API',
    ['module']
)


def render_prometheus():
    """
    Génère le texte des métriques Prometheus
    """
    from prometheus_client import generate_latest
    return generate_latest()


def incr(metric_name):
    """
    Incrémente un compteur de métriques
    """
    try:
        # Mapping des noms de métriques vers les compteurs
        metric_map = {
            'education_api_errors': api_errors,
            'business_api_errors': api_errors,
            'hospital_api_errors': api_errors,
        }
        if metric_name in metric_map:
            metric_map[metric_name].inc()
        else:
            # Métrique générique
            api_errors.labels('unknown').inc()
    except Exception:
        pass
