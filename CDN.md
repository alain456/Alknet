# Guide CDN pour Assets Statiques - Isoko Hub

## 📋 Vue d'ensemble

Utiliser un CDN (Content Delivery Network) pour les assets statiques améliore la latence, réduit la charge serveur et fournit une meilleure expérience utilisateur.

## 🚀 Options de CDN

### Options recommandées

| Provider | Avantages | Coût |
|----------|-----------|------|
| **Cloudflare** | Gratuit, facile, SSL | Gratuit/Tier payant |
| **AWS CloudFront** | Intégré AWS, scalable | Pay-as-you-go |
| **Fastly** | Edge computing, rapide | Pay-as-you-go |
| **DigitalOcean Spaces** | Simple, S3-compatible | Pay-as-you-go |
| **BunnyCDN** | Pas cher, rapide | Très abordable |

## ⚙️ Configuration avec Cloudflare (Recommandé)

### 1. Créer un compte Cloudflare

1. Allez sur https://dash.cloudflare.com/
2. Ajoutez votre domaine (ex: isokohub.bi)
3. Suivez les instructions pour changer les nameservers

### 2. Configuration Django

```python
# config/settings.py

# En production, utiliser CDN
if not DEBUG:
    STATIC_URL = 'https://cdn.isokohub.bi/static/'
    MEDIA_URL = 'https://cdn.isokohub.bi/media/'
else:
    STATIC_URL = '/static/'
    MEDIA_URL = '/media/'
```

### 3. Variables d'environnement

```bash
# .env
CDN_ENABLED=1
CDN_DOMAIN=cdn.isokohub.bi
STATIC_URL=https://cdn.isokohub.bi/static/
MEDIA_URL=https://cdn.isokohub.bi/media/
```

## 📦 Configuration avec AWS S3 + CloudFront

### 1. Installer django-storages

```bash
pip install django-storages[boto3]
```

### 2. Configuration

```python
# config/settings.py
import os

if not DEBUG:
    # AWS S3
    AWS_ACCESS_KEY_ID = os.environ.get('AWS_ACCESS_KEY_ID')
    AWS_SECRET_ACCESS_KEY = os.environ.get('AWS_SECRET_ACCESS_KEY')
    AWS_STORAGE_BUCKET_NAME = os.environ.get('AWS_STORAGE_BUCKET_NAME')
    AWS_S3_REGION_NAME = os.environ.get('AWS_S3_REGION_NAME', 'us-east-1')
    AWS_S3_CUSTOM_DOMAIN = os.environ.get('AWS_S3_CUSTOM_DOMAIN')  # CloudFront domain

    AWS_S3_OBJECT_PARAMETERS = {
        'CacheControl': 'max-age=86400',
    }

    AWS_DEFAULT_ACL = 'public-read'

    # Static files
    STATICFILES_STORAGE = 'storages.backends.s3boto3.S3Boto3Storage'
    STATIC_URL = f'https://{AWS_S3_CUSTOM_DOMAIN}/static/'

    # Media files
    DEFAULT_FILE_STORAGE = 'storages.backends.s3boto3.S3Boto3Storage'
    MEDIA_URL = f'https://{AWS_S3_CUSTOM_DOMAIN}/media/'
```

### 3. Variables d'environnement

```bash
# .env
AWS_ACCESS_KEY_ID=your_access_key
AWS_SECRET_ACCESS_KEY=your_secret_key
AWS_STORAGE_BUCKET_NAME=isoko-hub-static
AWS_S3_REGION_NAME=us-east-1
AWS_S3_CUSTOM_DOMAIN=d111111abcdef8.cloudfront.net
```

## 🔄 Collectstatic avec CDN

### Commande

```bash
# Upload les fichiers statiques vers S3/CDN
python manage.py collectstatic

# En configuration Cloudflare simple, nginx sert les fichiers
# Cloudflare les cache automatiquement
```

### Nginx configuration

```nginx
# deploy/nginx/default.conf
location /static/ {
    alias /app/static/;
    expires 1y;
    add_header Cache-Control "public, immutable";
    gzip_static on;
}

location /media/ {
    alias /app/media/;
    expires 1y;
    add_header Cache-Control "public, immutable";
}
```

## 🎯 Cache Headers

### Django settings

```python
# config/settings.py
STATICFILES_STORAGE = 'django.contrib.staticfiles.storage.StaticFilesStorage'

# Cache headers pour static files
STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'
```

### Dans les vues

```python
from django.views.decorators.cache import cache_control

@cache_control(max_age=3600, public=True)
def static_view(request):
    # Votre vue
    pass
```

## 📊 Monitoring CDN

### Cloudflare Analytics

1. Tableau de bord Cloudflare → Analytics
2. Surveiller : Bandwidth, Requests, Cache hit rate
3. Alertes : High traffic, errors

### AWS CloudWatch

1. CloudWatch → Metrics → CloudFront
2. Surveiller : Requests, 4xx/5xx errors, Latency

## 🧪 Testing

### Vérifier les headers

```bash
curl -I https://cdn.isokohub.bi/static/css/main.css

# Devrait contenir :
# Cache-Control: max-age=31536000
# CF-Cache-Status: HIT
```

### Test local

```python
# settings.py
DEBUG = False  # Pour tester CDN
CDN_ENABLED = 0  # Désactiver CDN pour le test
```

## 🎯 Meilleures pratiques

1. **Versioning** : Utilisez hashed filenames (ex: main.a1b2c3.css)
2. **Cache-Control** : Long TTL pour assets immuables (1 an)
3. **Cache invalidation** : Version filenames pour forcer refresh
4. **Compression** : Gzip pour CSS/JS
5. **HTTP/2** : Activé sur CloudFront/Cloudflare
6. **Fallback** : Serveur local si CDN down
7. **SSL** : Toujours HTTPS

## 📚 Ressources

- [Cloudflare CDN docs](https://developers.cloudflare.com/cdn/)
- [AWS CloudFront docs](https://docs.aws.amazon.com/AmazonCloudFront/)
- [django-storages docs](https://django-storages.readthedocs.io/)
