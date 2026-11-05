# Guide du Cache Redis - Isoko Hub

## 📋 Vue d'ensemble

Isoko Hub utilise Redis comme backend de cache distribué pour améliorer les performances et réduire la charge sur la base de données.

## 🚀 Installation

### Docker Compose

Redis est déjà configuré dans `docker-compose.yml` :

```bash
docker compose up -d redis
```

### Dépendances

```bash
pip install django-redis redis
```

## ⚙️ Configuration

### Settings Django

Dans `config/settings.py` :

```python
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.redis.RedisCache',
        'LOCATION': 'redis://redis:6379/0',
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
        },
        'KEY_PREFIX': 'isoko',
        'TIMEOUT': 300,  # 5 minutes par défaut
    }
}
```

### Variables d'environnement

Dans `.env` :

```bash
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_DB=0
```

## 💡 Utilisation

### Cache basique

```python
from django.core.cache import cache

# Mettre en cache
cache.set('business_list', businesses, timeout=300)

# Récupérer du cache
businesses = cache.get('business_list')

# Supprimer du cache
cache.delete('business_list')

# Vérifier si une clé existe
if cache.get('business_list'):
    # Utiliser le cache
    pass
```

### Cache avec fallback

```python
from django.core.cache import cache

def get_business_categories():
    categories = cache.get('business_categories')
    if categories is None:
        categories = list(BusinessCategory.objects.all())
        cache.set('business_categories', categories, timeout=3600)
    return categories
```

### Cache décorateur

```python
from django.core.cache import cache
from functools import wraps

def cache_result(timeout=300, key_prefix=''):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            cache_key = f"{key_prefix}:{func.__name__}:{args}:{kwargs}"
            result = cache.get(cache_key)
            if result is None:
                result = func(*args, **kwargs)
                cache.set(cache_key, result, timeout)
            return result
        return wrapper
    return decorator

@cache_result(timeout=600, key_prefix='business')
def get_business_by_slug(slug):
    return Business.objects.get(slug=slug)
```

### Cache de vues

```python
from django.views.decorators.cache import cache_page

@cache_page(60 * 15)  # 15 minutes
def public_hospitals(request):
    hospitals = HospitalProfile.objects.filter(is_active=True)
    return render(request, 'hospitals.html', {'hospitals': hospitals})
```

### Cache d'API DRF

```python
from rest_framework_extensions.cache import decorators

@decorators.cache_response(timeout=60 * 5)
def list(request):
    queryset = Business.objects.all()
    serializer = BusinessSerializer(queryset, many=True)
    return Response(serializer.data)
```

## 📊 Stratégies de cache

### 1. Cache de requêtes fréquentes

```python
# Liste des catégories (rarement change)
def get_categories():
    cache_key = 'categories:all'
    categories = cache.get(cache_key)
    if categories is None:
        categories = list(BusinessCategory.objects.all())
        cache.set(cache_key, categories, timeout=3600)  # 1 heure
    return categories
```

### 2. Cache de calculs coûteux

```python
# Calcul de statistiques
def get_hospital_stats(hospital_id):
    cache_key = f'hospital:{hospital_id}:stats'
    stats = cache.get(cache_key)
    if stats is None:
        stats = calculate_stats(hospital_id)
        cache.set(cache_key, stats, timeout=300)  # 5 minutes
    return stats
```

### 3. Cache de sessions utilisateur

```python
# Profil utilisateur
def get_user_profile(user_id):
    cache_key = f'user:{user_id}:profile'
    profile = cache.get(cache_key)
    if profile is None:
        profile = UserProfile.objects.get(user_id=user_id)
        cache.set(cache_key, profile, timeout=600)  # 10 minutes
    return profile
```

## 🔄 Invalidation du cache

### Invalidation manuelle

```python
# Supprimer une clé spécifique
cache.delete('business_list')

# Supprimer par pattern (requiert redis-py)
from django.core.cache import cache
import redis

r = redis.from_url('redis://redis:6379/0')
for key in r.scan_iter(match='business:*'):
    cache.delete(key)
```

### Invalidation sur modification

```python
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver

@receiver(post_save, sender=Business)
@receiver(post_delete, sender=Business)
def invalidate_business_cache(sender, instance, **kwargs):
    # Invalider le cache lié à cette entreprise
    cache.delete(f'business:{instance.id}')
    cache.delete('business_list')
```

### Invalidation avec tags (django-cacheops)

```python
# Si vous utilisez django-cacheops
from cacheops import invalidate_obj

invalidate_obj(business)  # Invalide tout le cache lié à cet objet
```

## 🎯 Meilleures pratiques

1. **Cache les lectures, pas les écritures**
   - ✅ Cache les GET, listes, calculs
   - ❌ Ne cachez pas les POST, PUT, DELETE

2. **Timeouts appropriés**
   - Données statiques : 1 heure+
   - Données dynamiques : 5-15 minutes
   - Données critiques : 1-5 minutes

3. **Key naming**
   - Utilisez des préfixes : `business:`, `user:`, `hospital:`
   - Incluez l'ID ou slug : `business:123`, `business:biu`
   - Hiérarchie : `hospital:123:appointments:today`

4. **Gérez les miss**
   - Toujours vérifier `if cached is None`
   - Utilisez `cache.get_or_set()` pour simplifier

5. **Monitoring**
   - Surveillez le hit rate avec Redis INFO
   - Alertes si hit rate < 80%

```python
# get_or_set
businesses = cache.get_or_set(
    'business_list',
    lambda: list(Business.objects.all()),
    timeout=300
)
```

## 🔍 Monitoring

### Statistiques Redis

```bash
# Connectez-vous à Redis
docker exec -it isoko_hub-redis-1 redis-cli

# Voir les stats
INFO stats

# Voir la taille du cache
DBSIZE

# Voir les clés (attention en prod)
KEYS isoko:*

# Voir les détails d'une clé
GET isoko:business:123
```

### Hit rate

```python
# Dans Django
from django.core.cache import cache

# Pas de hit rate natif, mais vous pouvez le calculer
# en instrumentant vos appels cache.get()
```

## 🧪 Testing

### Tests avec cache désactivé

```python
from django.test import override_settings
from django.core.cache import cache

@override_settings(CACHES={
    'default': {
        'BACKEND': 'django.core.cache.backends.dummy.DummyCache',
    }
})
def test_without_cache():
    # Cache ne fonctionne pas
    pass
```

### Clear cache avant tests

```python
from django.test import TestCase

class MyTestCase(TestCase):
    def setUp(self):
        cache.clear()
        super().setUp()
```

## 📚 Ressources

- [Django cache documentation](https://docs.djangoproject.com/en/5.2/topics/cache/)
- [django-redis documentation](https://github.com/jazzband/django-redis)
- [Redis documentation](https://redis.io/docs/)
