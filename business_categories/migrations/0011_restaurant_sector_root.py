"""Secteur « Restauration » autonome.

Les sous-catégories Restaurant / Café / Bar / Traiteur (module
``restaurant``) passent du secteur mixte « Hôtellerie et tourisme »
à leur propre racine publique « Restauration ». Les ids des catégories
et des entreprises ne changent pas ; seul le parent est déplacé.
"""
from django.db import migrations

FOOD_SLUGS = ('restaurant', 'cafe', 'bar', 'traiteur', 'resto')
FOOD_NAMES = ('Restaurant', 'Café', 'Cafe', 'Bar', 'Traiteur')


def create_restaurant_root(apps, schema_editor):
    Category = apps.get_model('business_categories', 'BusinessCategory')
    root, _created = Category.objects.get_or_create(
        slug='restauration',
        defaults={
            'name': 'Restauration',
            'description': 'Restaurants, cafés, bars et traiteurs : menu et réservation de table.',
            'icon': 'Utensils',
            'module': 'restaurant',
            'is_visible': True,
            'parent': None,
        },
    )
    changed = []
    if root.parent_id is not None:
        root.parent = None
        changed.append('parent')
    if root.module != 'restaurant':
        root.module = 'restaurant'
        changed.append('module')
    if not root.is_visible:
        root.is_visible = True
        changed.append('is_visible')
    if changed:
        root.save(update_fields=[*changed, 'updated_at'])

    Category.objects.filter(slug__in=FOOD_SLUGS).exclude(pk=root.pk).update(parent=root)
    Category.objects.filter(
        name__in=FOOD_NAMES, parent__isnull=False,
    ).exclude(slug__in=FOOD_SLUGS).update(parent=root)


def restore_hotel_tourism_parent(apps, schema_editor):
    Category = apps.get_model('business_categories', 'BusinessCategory')
    root = Category.objects.filter(slug='restauration').first()
    if not root:
        return
    hotel_root = Category.objects.filter(slug='hotellerie-et-tourisme').first()
    if hotel_root:
        Category.objects.filter(parent=root).update(parent=hotel_root)
        if not Category.objects.filter(parent=root).exists():
            root.delete()


class Migration(migrations.Migration):
    dependencies = [
        ('business_categories', '0010_restaurant_module'),
    ]

    operations = [
        migrations.RunPython(create_restaurant_root, restore_hotel_tourism_parent),
    ]
