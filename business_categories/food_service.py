"""Restauration (café, bar, traiteur, restaurant) — pas un hébergement."""

FOOD_NAME_TOKENS = ('restaurant', 'resto', 'traiteur', 'café', 'cafe')
FOOD_EXACT = frozenset({'bar', 'café', 'cafe'})


def _category_blob(category):
    if not category:
        return ''
    return f'{getattr(category, "name", "") or ""} {getattr(category, "slug", "") or ""}'.lower()


def is_food_service_category(category):
    """Restaurant, bar, café, traiteur — même sous « Hôtellerie et tourisme »."""
    if not category:
        return False
    blob = _category_blob(category)
    if any(token in blob for token in FOOD_NAME_TOKENS):
        return True
    slug = (getattr(category, 'slug', '') or '').lower()
    name = (getattr(category, 'name', '') or '').lower().strip()
    return slug in FOOD_EXACT or name in FOOD_EXACT


def is_restaurant_root(category):
    """Racine « Restauration » : on ne s'inscrit pas dessus, il faut une sous-catégorie."""
    if not category or getattr(category, 'parent_id', None):
        return False
    return (getattr(category, 'module', '') or '') == 'restaurant'


FOOD_SLUGS = frozenset({'restaurant', 'resto', 'cafe', 'café', 'bar', 'traiteur'})


def is_restaurant_business(business):
    """Établissement de restauration (fiche /restaurants), pas un hôtel.

    Source de vérité unique : le ``module`` de la catégorie principale
    (« restaurant »), avec repli sur le slug pour les catégories legacy
    créées avant l'attribution du module. La détection par mots-clés du
    nom est réservée à la création de catégorie (héritage du module).
    """
    if not business:
        return False
    category = getattr(business, 'primary_category', None) or getattr(business, 'category', None)
    if not category:
        return False
    if (getattr(category, 'module', '') or '') == 'restaurant':
        return True
    return (getattr(category, 'slug', '') or '').lower() in FOOD_SLUGS
