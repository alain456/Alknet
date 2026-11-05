# Guide Celery - Isoko Hub

## 📋 Vue d'ensemble

Celery est utilisé pour exécuter des tâches asynchrones (emails, rapports, webhooks) en arrière-plan sans bloquer les requêtes API.

## 🚀 Installation

### Dépendances

```bash
pip install django-celery-beat django-celery-results
```

### Docker Compose

```bash
# Démarrer Redis, Celery Worker, Celery Beat et Flower
docker compose --profile celery up -d

# Flower UI : http://localhost:5555
```

## ⚙️ Configuration

### Settings Django

Configuration dans `config/settings.py` :

```python
CELERY_BROKER_URL = 'redis://redis:6379/1'
CELERY_RESULT_BACKEND = 'redis://redis:6379/2'

CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TIMEZONE = 'UTC'
CELERY_ENABLE_UTC = True

# Tâches périodiques
CELERY_BEAT_SCHEDULER = 'django_celery_beat.schedulers:DatabaseScheduler'

# Limits
CELERY_TASK_TIME_LIMIT = 30 * 60  # 30 minutes
CELERY_TASK_SOFT_TIME_LIMIT = 25 * 60  # 25 minutes
```

## 💡 Utilisation

### Tâche simple

```python
# tasks.py dans une app (ex: hospital/tasks.py)
from celery import shared_task
from django.core.mail import send_mail

@shared_task
def send_appointment_confirmation_email(appointment_id):
    from hospital.models import Appointment
    appointment = Appointment.objects.get(id=appointment_id)
    send_mail(
        'Confirmation de rendez-vous',
        'Votre rendez-vous est confirmé.',
        'noreply@isokohub.bi',
        [appointment.patient.email],
    )
    return f"Email envoyé à {appointment.patient.email}"
```

### Appeler une tâche

```python
# Appel asynchrone (return immédiat)
from hospital.tasks import send_appointment_confirmation_email
send_appointment_confirmation_email.delay(appointment_id)

# Appel synchrone (attend le résultat)
result = send_appointment_confirmation_email.apply_async(args=[appointment_id])
result.get(timeout=30)

# Appliquer avec ETA (exécution différée)
from datetime import datetime, timedelta
eta = datetime.utcnow() + timedelta(hours=1)
send_appointment_confirmation_email.apply_async(args=[appointment_id], eta=eta)
```

### Tâche avec retry

```python
from celery import shared_task
from celery.exceptions import Retry
import time

@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def process_burundipay_webhook(self, payload):
    try:
        # Traitement webhook
        result = call_burundipay_api(payload)
        return result
    except Exception as exc:
        # Retry après 60 secondes
        raise self.retry(exc=exc, countdown=60)
```

### Tâche périodique (Celery Beat)

```python
# tasks.py
from celery import shared_task
from celery.schedules import crontab

@shared_task
def cleanup_old_sessions():
    """Nettoyer les sessions expirées"""
    from django.contrib.sessions.models import Session
    Session.objects.filter(expire_date__lt=timezone.now()).delete()

# Dans Django Admin → Celery Beat → Periodic Tasks
# Ou config/beat_schedule.py
from celery.schedules import crontab

app.conf.beat_schedule = {
    'cleanup-sessions-daily': {
        'task': 'hospital.tasks.cleanup_old_sessions',
        'schedule': crontab(hour=2, minute=0),  # Tous les jours à 2h
    },
}
```

## 📊 Exemples de tâches utiles

### Emails asynchrones

```python
@shared_task
def send_bulk_email(user_ids, subject, message):
    from accounts.models import User
    users = User.objects.filter(id__in=user_ids)
    for user in users:
        send_mail(subject, message, 'noreply@isokohub.bi', [user.email])
```

### Génération de rapports

```python
@shared_task
def generate_monthly_report(hospital_id, month, year):
    from hospital.models import HospitalProfile
    from reportlab.pdfgen import canvas
    import io

    hospital = HospitalProfile.objects.get(id=hospital_id)
    # Génération PDF...
    # Sauvegarde dans media/reports/
    return report_path
```

### Traitement webhooks

```python
@shared_task(bind=True, max_retries=3)
def process_payment_webhook(self, payload):
    try:
        payment = process_payment(payload)
        return payment.id
    except Exception as exc:
        raise self.retry(exc=exc, countdown=60)
```

### Notifications push

```python
@shared_task
def send_push_notification(user_id, title, message):
    from accounts.models import User
    user = User.objects.get(id=user_id)
    # Envoyer notification via Firebase/OneSignal
    pass
```

## 🔍 Monitoring

### Flower UI

Flower fournit une interface web pour monitorer Celery :

```bash
# Accès : http://localhost:5555
docker compose --profile celery up celery_flower
```

### Commandes CLI

```bash
# Voir les workers actifs
celery -A config inspect active

# Voir les tâches enregistrées
celery -A config inspect registered

# Voir les statistiques
celery -A config inspect stats

# Purge les tâches (attention !)
celery -A config purge
```

### Monitoring dans le code

```python
from celery import current_task

@shared_task(bind=True)
def task_with_logging(self):
    task_id = current_task.request.id
    print(f"Task ID: {task_id}")
    # Votre logique
```

## 🧪 Testing

### Test de tâches synchrones

```python
from django.test import TestCase
from celery import current_app
from celery.testing import TaskRunner

class TestCeleryTasks(TestCase):
    def test_send_email_task(self):
        with TaskRunner() as runner:
            result = runner.apply(
                'hospital.tasks.send_appointment_confirmation_email',
                args=[appointment_id]
            )
            self.assertEqual(result.result, "Email envoyé à ...")
```

### Test avec worker local

```bash
# Terminal 1 : Worker
celery -A config worker -l info

# Terminal 2 : Python
python manage.py shell
>>> from hospital.tasks import send_appointment_confirmation_email
>>> send_appointment_confirmation_email.delay(appointment_id)
```

## 🎯 Meilleures pratiques

1. **Idempotence** : Les tâches doivent pouvoir être exécutées plusieurs fois sans effets secondaires
2. **Timeouts** : Définissez toujours des time limits raisonnables
3. **Retries** : Utilisez les retries pour les erreurs transitoires
4. **Monitoring** : Surveillez Flower pour les tâches en échec
5. **Logs** : Loguez le début et la fin des tâches
6. **Petites tâches** : Divisez les grosses tâches en plus petites

```python
@shared_task(bind=True)
def task_with_logging(self, appointment_id):
    logger.info(f"Task {self.request.id} started for appointment {appointment_id}")
    try:
        # Logique
        logger.info(f"Task {self.request.id} completed")
    except Exception as e:
        logger.error(f"Task {self.request.id} failed: {e}")
        raise
```

## 📚 Ressources

- [Celery documentation](https://docs.celeryproject.org/)
- [django-celery-beat](https://github.com/celery/django-celery-beat)
- [Flower documentation](https://flower.readthedocs.io/)
