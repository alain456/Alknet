# Guide d'Optimisation Base de Données - Isoko Hub

## 📋 Vue d'ensemble

Ce guide couvre les techniques d'optimisation des requêtes Django pour améliorer les performances d'Isoko Hub.

## 🚀 Techniques d'Optimisation

### 1. select_related (Foreign Keys)

Utilisez `select_related` pour les relations ForeignKey (JOIN SQL).

**Avant (N+1 queries) :**
```python
doctors = DoctorProfile.objects.all()
for doctor in doctors:
    print(doctor.hospital.name)  # Query par itération
```

**Après (1 query) :**
```python
doctors = DoctorProfile.objects.select_related('hospital').all()
for doctor in doctors:
    print(doctor.hospital.name)  # Pas de query supplémentaire
```

**Pour plusieurs FK :**
```python
appointments = Appointment.objects.select_related(
    'doctor', 'patient', 'hospital', 'service'
).all()
```

### 2. prefetch_related (Many-to-Many, Reverse FK)

Utilisez `prefetch_related` pour les relations Many-to-Many et reverse ForeignKey.

**Avant (N+1 queries) :**
```python
hospital = HospitalProfile.objects.get(id=1)
for doctor in hospital.doctors.all():
    print(doctor.specialties.all())  # Query par doctor
```

**Après (2 queries) :**
```python
hospital = HospitalProfile.objects.prefetch_related('doctors__specialties').get(id=1)
for doctor in hospital.doctors.all():
    print(doctor.specialties.all())  # Pas de query supplémentaire
```

**Prefetch personnalisé :**
```python
from django.db.models import Prefetch

active_services = Service.objects.filter(status='ACTIVE')
hospitals = HospitalProfile.objects.prefetch_related(
    Prefetch('services', queryset=active_services)
).all()
```

### 3. only() et defer()

Réduisez les champs chargés quand vous n'avez pas besoin de tous les champs.

**only() - Charger seulement certains champs :**
```python
# Au lieu de charger tout l'objet
doctors = DoctorProfile.objects.all()

# Charger seulement les champs nécessaires
doctors = DoctorProfile.objects.only('id', 'full_name', 'user_id')
```

**defer() - Exclure certains champs (champs lourds) :**
```python
# Exclure les champs Text/JSON
doctors = DoctorProfile.objects.defer('bio', 'qualifications')
```

### 4. Annotation et Aggregation

Faites les calculs en base de données au lieu en Python.

**Avant (Python) :**
```python
appointments = Appointment.objects.filter(hospital=hospital)
total = sum(appt.consultation_fee for appt in appointments)
```

**Après (DB) :**
```python
from django.db.models import Sum

total = Appointment.objects.filter(hospital=hospital).aggregate(
    total=Sum('consultation_fee')
)['total']
```

### 5. Paginator cursor-based

Évitez le coûteux offset/limit avec cursor-based pagination.

**Avant (offset/limit) :**
```python
# Page 1000 : skip 9990 rows (très coûteux)
page = 1000
appointments = Appointment.objects.all()[page*20:(page+1)*20]
```

**Après (cursor-based) :**
```python
from rest_framework.pagination import CursorPagination

class CursorPagination(CursorPagination):
    page_size = 20
    ordering = '-created_at'
```

### 6. Index de base de données

Ajoutez des indexes sur les champs fréquemment filtrés.

```python
class Appointment(models.Model):
    hospital = models.ForeignKey(HospitalProfile, on_delete=models.CASCADE, db_index=True)
    doctor = models.ForeignKey(DoctorProfile, on_delete=models.CASCADE, db_index=True)
    appointment_time = models.DateTimeField(db_index=True)
    status = models.CharField(max_length=20, db_index=True)

    class Meta:
        indexes = [
            models.Index(fields=['hospital', 'status']),
            models.Index(fields=['doctor', 'appointment_time']),
            models.Index(fields=['-created_at']),
        ]
```

## 📊 Index Recommandés

### Hospital

```python
class DoctorProfile(models.Model):
    hospital = models.ForeignKey(HospitalProfile, on_delete=models.CASCADE, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    staff_category = models.CharField(max_length=50, db_index=True)

    class Meta:
        indexes = [
            models.Index(fields=['hospital', 'is_active']),
            models.Index(fields=['staff_category', 'is_active']),
        ]

class Appointment(models.Model):
    hospital = models.ForeignKey(HospitalProfile, on_delete=models.CASCADE, db_index=True)
    doctor = models.ForeignKey(DoctorProfile, on_delete=models.CASCADE, db_index=True)
    patient = models.ForeignKey(User, on_delete=models.CASCADE, db_index=True)
    appointment_time = models.DateTimeField(db_index=True)
    status = models.CharField(max_length=20, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        indexes = [
            models.Index(fields=['hospital', 'appointment_time']),
            models.Index(fields=['doctor', 'appointment_time']),
            models.Index(fields=['patient', 'status']),
            models.Index(fields=['-created_at']),
        ]
```

### Businesses

```python
class Business(models.Model):
    primary_category = models.ForeignKey(BusinessCategory, on_delete=models.SET_NULL, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    verification_status = models.CharField(max_length=20, db_index=True)
    slug = models.SlugField(max_length=80, db_index=True)

    class Meta:
        indexes = [
            models.Index(fields=['primary_category', 'is_active']),
            models.Index(fields=['verification_status', 'is_active']),
            models.Index(fields=['slug']),
        ]
```

## 🔍 Détection des N+1 Queries

### Django Debug Toolbar

```python
# settings.py
if DEBUG:
    INSTALLED_APPS += ['debug_toolbar']
    MIDDLEWARE += ['debug_toolbar.middleware.DebugToolbarMiddleware']
```

### django-extensions

```bash
# Afficher les queries
python manage.py shell_plus --print-sql

# Profile les queries
python manage.py shell_plus --print-sql --profiler
```

### pytest-django

```python
# pytest.ini
addopts =
    --debug-mode
    --ds=config.settings
```

## 🎯 Checklist d'Optimisation

### Avant d'optimiser

1. ✅ Identifier les endpoints lents (log temps d'exécution)
2. ✅ Activer Django Debug Toolbar
3. ✅ Utiliser `django-extensions shell_plus --print-sql`
4. ✅ Analyser les N+1 queries

### Pendant l'optimisation

1. ✅ Ajouter `select_related` pour les FK
2. ✅ Ajouter `prefetch_related` pour les M2M
3. ✅ Utiliser `only()` pour réduire les champs
4. ✅ Utiliser `defer()` pour exclure les champs lourds
5. ✅ Déplacer les calculs en DB (annotation/aggregation)
6. ✅ Ajouter des indexes sur les champs filtrés
7. ✅ Utiliser cursor-based pagination

### Après l'optimisation

1. ✅ Mesurer l'amélioration (temps d'exécution)
2. ✅ Vérifier le nombre de queries
3. ✅ Monitorer en production (Sentry, Prometheus)
4. ✅ Documenter les changements

## 📈 Monitoring des Performances

### Métriques à surveiller

- Temps de réponse des endpoints
- Nombre de queries par requête
- Temps d'exécution des queries
- Cache hit rate
- Index usage

### Outils

- **Sentry** : Performance monitoring
- **Prometheus** : Métriques DB
- **Django Debug Toolbar** : Développement
- **django-silk** : Profiling requests

## 🧪 Testing des Optimisations

```python
from django.test import TestCase
from django.test.utils import override_settings
from django.db import connection
from django.test.utils import CaptureQueriesContext

class QueryOptimizationTest(TestCase):
    def test_select_related_optimization(self):
        with CaptureQueriesContext(connection) as queries:
            doctors = list(DoctorProfile.objects.select_related('hospital').all()[:10])
            self.assertEqual(len(queries), 1)  # 1 query au lieu de 11

    def test_prefetch_related_optimization(self):
        with CaptureQueriesContext(connection) as queries:
            hospital = HospitalProfile.objects.prefetch_related('doctors').first()
            _ = list(hospital.doctors.all())
            self.assertEqual(len(queries), 2)  # 2 queries au lieu de N+1
```

## 📚 Ressources

- [Django QuerySet optimization](https://docs.djangoproject.com/en/5.2/topics/db/optimization/)
- [select_related vs prefetch_related](https://stackoverflow.com/questions/31237042/django-select-related-vs-prefetch-related)
- [Django Debug Toolbar](https://django-debug-toolbar.readthedocs.io/)
