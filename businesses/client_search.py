"""Recherche publique sans IA : synonymes, lieu, classement sur les fiches réelles."""
from __future__ import annotations

import re
import unicodedata
from datetime import timedelta
from urllib.parse import quote

from django.db.models import Avg, Count, Q, Sum
from django.utils import timezone

STOPWORDS = {
    'je', 'tu', 'cherche', 'chercher', 'recherche', 'trouver', 'trouve', 'moi',
    'un', 'une', 'des', 'de', 'du', 'la', 'le', 'les', 'pour', 'avec', 'sur',
    'dans', 'au', 'aux', 'a', 'à', 'et', 'ou', 'qui', 'que', 'mon', 'ma', 'mes',
    'the', 'a', 'an', 'find', 'looking', 'for', 'in', 'at', 'me', 'my', 'of',
}

# Mot saisi → autres formes à chercher (catégories / métiers déjà en base).
SYNONYMS = {
    'restaurant': ['restaurant', 'resto', 'restauration', 'cafe', 'café', 'snack', 'bar'],
    'hotel': ['hotel', 'hôtel', 'hotellerie', 'hôtellerie', 'chambre', 'hebergement', 'hébergement'],
    'hopital': ['hopital', 'hôpital', 'clinique', 'medecin', 'médecin', 'docteur', 'sante', 'santé'],
    'pharmacie': ['pharmacie', 'medicament', 'médicament', 'officine'],
    'construction': ['construction', 'macon', 'maçon', 'architecte', 'plombier', 'electricien', 'électricien', 'batiment', 'bâtiment'],
    'commerce': ['boutique', 'magasin', 'produit', 'commerce', 'shop'],
    'education': ['universite', 'université', 'ecole', 'école', 'formation', 'etudiant', 'étudiant'],
}

LOCATION_HINTS = ('à', 'a', 'au', 'aux', 'in', 'dans')


def fold(text: str) -> str:
    raw = unicodedata.normalize('NFKD', text or '')
    return ''.join(c for c in raw if not unicodedata.combining(c)).lower().strip()


def french_needles(token: str) -> list[str]:
    """Formes à passer à ILIKE : « ecole » trouve aussi « École »."""
    base = fold(token)
    if not base:
        return []
    found = {base}
    swaps = {'e': ('é', 'è', 'ê'), 'a': ('à', 'â'), 'o': ('ô',), 'u': ('ù', 'û'), 'i': ('î', 'ï'), 'c': ('ç',)}
    for index, char in enumerate(base):
        for accented in swaps.get(char, ()):
            found.add(base[:index] + accented + base[index + 1:])
    return list(found)


def field_contains(field: str, token: str) -> Q:
    cond = Q()
    for needle in french_needles(token):
        cond |= Q(**{f'{field}__icontains': needle})
    return cond


def expand_tokens(words: list[str]) -> list[str]:
    folded = [fold(w) for w in words if fold(w)]
    extra = []
    for word in folded:
        for group in SYNONYMS.values():
            if word in {fold(g) for g in group}:
                extra.extend(fold(g) for g in group)
    seen = []
    for token in folded + extra:
        if token and token not in seen:
            seen.append(token)
    return seen


def split_query(q: str, location: str = '') -> tuple[list[str], str]:
    text = (q or '').strip()
    loc = (location or '').strip()
    if not loc:
        match = re.search(r'\b(?:à|a|au|aux|in|dans)\s+([A-Za-zÀ-ÿ][\wÀ-ÿ\'\- ]{1,40})$', text, re.I)
        if match:
            loc = match.group(1).strip(' ,.')
            text = text[:match.start()].strip()
    words = [
        w for w in re.findall(r"[A-Za-zÀ-ÿ0-9][A-Za-zÀ-ÿ0-9'\-]{1,}", text)
        if fold(w) not in STOPWORDS
    ]
    return expand_tokens(words), loc


def _score_text(hay: str, tokens: list[str], location: str) -> int:
    blob = fold(hay)
    if not blob:
        return 0
    score = 0
    for token in tokens:
        if not token:
            continue
        if blob == token:
            score += 40
        elif blob.startswith(token):
            score += 28
        elif token in blob:
            score += 16
    if location and fold(location) in blob:
        score += 30
    return score


def _origin(lat, lng):
    try:
        lat_f = float(lat)
        lng_f = float(lng)
    except (TypeError, ValueError):
        return None
    if not (-90 <= lat_f <= 90 and -180 <= lng_f <= 180):
        return None
    return lat_f, lng_f


def _distance_km(lat1, lng1, lat2, lng2) -> float:
    from math import asin, cos, radians, sin, sqrt

    lat1, lng1, lat2, lng2 = map(radians, (lat1, lng1, lat2, lng2))
    hav = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lng2 - lng1) / 2) ** 2
    return 2 * 6371 * asin(sqrt(hav))


def _apply_near(row: dict, origin, lat, lng) -> dict:
    if not origin or lat is None or lng is None:
        return row
    km = _distance_km(origin[0], origin[1], float(lat), float(lng))
    if km <= 5:
        row['score'] += 50
    elif km <= 15:
        row['score'] += 35
    elif km <= 40:
        row['score'] += 18
    elif km <= 80:
        row['score'] += 8
    shown = 1 if km < 1 else round(km)
    suffix = 'moins d’1 km' if km < 1 else f'{shown} km'
    row['distance_km'] = round(km, 1)
    row['location'] = f"{row.get('location') or ''} · {suffix}".strip(' ·')
    return row


def _place_q(location: str) -> Q:
    loc = location.strip()
    return (
        Q(province__icontains=loc)
        | Q(commune__icontains=loc)
        | Q(zone__icontains=loc)
        | Q(quartier__icontains=loc)
        | Q(address__icontains=loc)
    )


def _token_q_business(tokens: list[str]) -> Q:
    cond = Q()
    for token in tokens:
        cond |= (
            field_contains('name', token)
            | field_contains('description', token)
            | field_contains('primary_category__name', token)
            | field_contains('province', token)
            | field_contains('commune', token)
        )
    return cond


def _href_for_business(business) -> str:
    from hotel.lodging import is_food_service_category, is_lodging_business

    cat = fold(business.primary_category.name if business.primary_category_id else '')
    name = fold(business.name)
    blob = f'{cat} {name}'
    bid = str(business.id)
    if is_lodging_business(business):
        return f'/hotels/{bid}'
    if is_food_service_category(business.primary_category):
        return f'/restaurants/{bid}'
    if any(k in blob for k in ('hopital', 'clinique', 'sante', 'medical')):
        return f'/hospitals/{bid}'
    if 'detail' in blob or 'pharmacie de detail' in blob or ('pharmac' in blob and 'gros' not in blob):
        return f'/businesses/{bid}/pharmacy'
    if 'gros' in blob:
        return f'/businesses/{bid}/catalog'
    if any(k in blob for k in ('universite', 'ecole', 'education', 'formation', 'cours particulier')):
        return f'/education/establishment/{bid}'
    if any(k in blob for k in ('boutique', 'commerce', 'mode', 'quincaillerie')):
        return f'/businesses/{bid}/shop'
    return f'/businesses?q={bid}'


def _number(value):
    try:
        return float(value) if value not in (None, '') else None
    except (TypeError, ValueError):
        return None


def _filter_options():
    from business_categories.models import BusinessCategory, ModuleKey
    from businesses.models import Business

    places = Business.objects.filter(
        is_active=True,
        verification_status='APPROVED',
    )
    provinces = list(places.order_by('province').values_list('province', flat=True).distinct())
    communes = list(places.exclude(commune='').order_by('commune').values_list('commune', flat=True).distinct())
    module_labels = dict(ModuleKey.choices)
    used_modules = set(
        BusinessCategory.objects.filter(is_visible=True)
        .exclude(module='')
        .values_list('module', flat=True)
        .distinct()
    )
    sectors = [
        {'value': module, 'label': module_labels.get(module, module.title())}
        for module in module_labels
        if module in used_modules
    ]
    return {'provinces': provinces, 'communes': communes, 'sectors': sectors}


def _row_matches_filters(row, *, province, commune, available, min_price, max_price, min_rating, max_distance, origin):
    if province and fold(row.get('province')) != fold(province):
        return False
    if commune and fold(row.get('commune')) != fold(commune):
        return False
    if available and not row.get('available'):
        return False
    price = _number(row.get('price'))
    if min_price is not None and (price is None or price < min_price):
        return False
    if max_price is not None and (price is None or price > max_price):
        return False
    if (min_price is not None or max_price is not None) and row.get('currency', 'BIF') not in ('BIF', 'FBu'):
        return False
    rating = _number(row.get('rating'))
    if min_rating is not None and (rating is None or rating < min_rating):
        return False
    distance = _number(row.get('distance_km'))
    if max_distance is not None and origin and (distance is None or distance > max_distance):
        return False
    return True


def _popular_establishments(limit=12):
    from businesses.models import Business
    from orders.models import Order
    from retail.models import RetailOrder
    from services.models import Service
    from wholesale.models import WholesaleOrder

    visible_business_ids = Business.objects.filter(
        is_active=True,
        verification_status='APPROVED',
    ).values_list('id', flat=True)
    reviews = {
        str(row['business_id']): {
            'rating': float(row['rating'] or 0),
            'reviews_count': int(row['reviews_count'] or 0),
        }
        for row in Service.objects.filter(
            status='ACTIVE', business_id__in=visible_business_ids,
        ).values('business_id').annotate(
            rating=Avg('rating'),
            reviews_count=Sum('reviews_count'),
        )
    }
    since = timezone.now() - timedelta(days=90)
    activity = {}
    order_sources = (
        (Order, 'business_id', {'payment_status': 'PAID', 'paid_at__gte': since}),
        (RetailOrder, 'retail_business_id', {'payment_status': 'PAID', 'paid_at__gte': since}),
        (WholesaleOrder, 'wholesale_business_id', {'payment_status': 'PAID', 'paid_at__gte': since}),
    )
    for model, business_field, filters in order_sources:
        rows = model.objects.filter(**filters).values(business_field).annotate(total=Count('id'))
        for row in rows:
            business_id = str(row[business_field])
            activity[business_id] = activity.get(business_id, 0) + row['total']

    active_ids = set(reviews) | set(activity)
    businesses = {
        str(row.id): row
        for row in Business.objects.filter(
            id__in=active_ids,
            is_active=True,
            verification_status='APPROVED',
        ).select_related('primary_category')
    }

    ranked = []
    for business_id, business in businesses.items():
        review_data = reviews.get(business_id, {'rating': 0, 'reviews_count': 0})
        activity_count = activity.get(business_id, 0)
        if not review_data['reviews_count'] and not activity_count:
            continue
        ranked.append((
            business,
            review_data,
            activity_count,
            review_data['reviews_count'] * 2 + activity_count,
        ))
    ranked.sort(key=lambda item: (item[3], item[1]['rating'], item[0].created_at), reverse=True)

    results = []
    for business, review_data, activity_count, _score in ranked[:limit]:
        results.append({
            'id': str(business.id),
            'name': business.name,
            'category': business.primary_category.name if business.primary_category_id else 'Entreprise',
            'province': business.province,
            'commune': business.commune,
            'location': ', '.join(part for part in (business.commune, business.province) if part),
            'logo': business.logo,
            'created_at': business.created_at.isoformat() if business.created_at else None,
            'rating': review_data['rating'] or None,
            'reviews_count': review_data['reviews_count'],
            'activity_count_90d': activity_count,
            'href': _href_for_business(business),
        })
    return results


def trending_establishments(limit=12):
    from businesses.models import Business

    visible = Business.objects.filter(
        is_active=True,
        verification_status='APPROVED',
    ).select_related('primary_category')
    recent = [
        {
            'id': str(business.id),
            'name': business.name,
            'category': business.primary_category.name if business.primary_category_id else 'Entreprise',
            'province': business.province,
            'commune': business.commune,
            'location': ', '.join(part for part in (business.commune, business.province) if part),
            'logo': business.logo,
            'created_at': business.created_at.isoformat() if business.created_at else None,
            'href': _href_for_business(business),
        }
        for business in visible.order_by('-created_at')[:limit]
    ]
    return {
        'recent': recent,
        'popular': _popular_establishments(limit),
        'popular_basis': 'Avis publics de services et commandes payées des 90 derniers jours',
        'generated_at': timezone.now().isoformat(),
    }


def search_catalog(
    q: str,
    location: str = '',
    limit: int = 12,
    near_lat=None,
    near_lng=None,
    province: str = '',
    commune: str = '',
    sector: str = '',
    available: bool = False,
    min_price=None,
    max_price=None,
    min_rating=None,
    max_distance=None,
) -> dict:
    from businesses.models import Business
    from business_categories.models import ModuleKey
    from hospital.models import DoctorProfile
    from offers.models import Offer
    from products.models import Product
    from retail.models import RetailProduct
    from services.models import Service
    from wholesale.models import WholesaleProduct

    tokens, loc = split_query(q, location)
    origin = None if loc else _origin(near_lat, near_lng)
    has_filters = any((
        province,
        commune,
        sector,
        available,
        min_price not in (None, ''),
        max_price not in (None, ''),
        min_rating not in (None, ''),
        max_distance not in (None, ''),
    ))
    can_browse = bool(origin or has_filters)
    if not tokens and not loc and not can_browse:
        return {
            'q': q,
            'location': loc,
            'near': bool(origin),
            'tokens': [],
            'filters': {'province': province, 'commune': commune, 'sector': sector, 'available': available},
            'filter_options': _filter_options(),
            'groups': _empty_groups(),
        }

    businesses = []
    bqs = Business.objects.filter(is_active=True, verification_status='APPROVED').select_related('primary_category')
    if loc:
        bqs = bqs.filter(_place_q(loc))
    if province:
        bqs = bqs.filter(province__iexact=province)
    if commune:
        bqs = bqs.filter(commune__iexact=commune)
    if sector:
        bqs = bqs.filter(primary_category__module__iexact=sector)
    business_reviews = {
        str(row['business_id']): {
            'rating': float(row['rating'] or 0),
            'reviews_count': int(row['reviews_count'] or 0),
        }
        for row in Service.objects.filter(status='ACTIVE', business__isnull=False)
        .values('business_id')
        .annotate(rating=Avg('rating'), reviews_count=Sum('reviews_count'))
    }
    matched = list(bqs.filter(_token_q_business(tokens))[:80]) if tokens else list(bqs[:80])
    if tokens and len(matched) < 80:
        have = {biz.id for biz in matched}
        folded_tokens = [fold(token) for token in tokens]
        for biz in bqs.exclude(id__in=have).select_related('primary_category')[:400]:
            blob = fold(' '.join(filter(None, [
                biz.name, biz.description, biz.commune, biz.province,
                biz.primary_category.name if biz.primary_category_id else '',
            ])))
            if any(token in blob for token in folded_tokens):
                matched.append(biz)
                if len(matched) >= 80:
                    break
    for biz in matched:
        hay = ' '.join(filter(None, [
            biz.name, biz.description, biz.province, biz.commune, biz.quartier,
            biz.primary_category.name if biz.primary_category_id else '',
        ]))
        score = _score_text(hay, tokens or [fold(loc)], loc)
        if score <= 0 and tokens:
            continue
        businesses.append({
            'kind': 'business',
            'id': str(biz.id),
            'title': biz.name,
            'subtitle': biz.primary_category.name if biz.primary_category_id else 'Entreprise',
            'location': ', '.join(p for p in [biz.commune, biz.province] if p),
            'province': biz.province,
            'commune': biz.commune,
            'rating': business_reviews.get(str(biz.id), {}).get('rating'),
            'reviews_count': business_reviews.get(str(biz.id), {}).get('reviews_count', 0),
            'sector': biz.primary_category.module if biz.primary_category_id else '',
            'score': score + (5 if biz.is_verified else 0),
            'href': _href_for_business(biz),
        })
        _apply_near(businesses[-1], origin, biz.latitude, biz.longitude)

    products = []
    pqs = Product.objects.filter(is_active=True, business__is_active=True, business__verification_status='APPROVED').select_related('business', 'business__primary_category')
    if sector:
        pqs = pqs.filter(business__primary_category__module__iexact=sector)
    if province:
        pqs = pqs.filter(business__province__iexact=province)
    if commune:
        pqs = pqs.filter(business__commune__iexact=commune)
    if tokens:
        cond = Q()
        for token in tokens:
            cond |= field_contains('name', token) | field_contains('description', token) | field_contains('business__name', token)
        pqs = pqs.filter(cond)
    if loc:
        pqs = pqs.filter(
            Q(business__province__icontains=loc)
            | Q(business__commune__icontains=loc)
            | Q(business__quartier__icontains=loc)
        )
    for product in pqs[:60]:
        hay = f'{product.name} {product.description} {product.business.name}'
        score = _score_text(hay, tokens or [fold(loc)], loc)
        products.append({
            'kind': 'product',
            'id': str(product.id),
            'title': product.name,
            'subtitle': product.business.name,
            'location': ', '.join(p for p in [product.business.commune, product.business.province] if p),
            'province': product.business.province,
            'commune': product.business.commune,
            'price': float(product.effective_price),
            'currency': 'BIF',
            'available': product.stock_available() > 0,
            'sector': product.business.primary_category.module if product.business.primary_category_id else '',
            'rating': None,
            'score': score,
            'href': f'/businesses/{product.business_id}/shop',
        })
        _apply_near(products[-1], origin, product.business.latitude, product.business.longitude)

    for retail in _pharmacy_products(RetailProduct, 'retail_business', tokens, loc, origin, province, commune, sector)[:40]:
        products.append(retail)
    for wholesale in _pharmacy_products(WholesaleProduct, 'wholesale_business', tokens, loc, origin, province, commune, sector)[:40]:
        products.append(wholesale)

    services = []
    sqs = Service.objects.filter(status='ACTIVE').select_related('business', 'category', 'professional')
    if sector:
        if sector != ModuleKey.SERVICES:
            sqs = sqs.filter(
                Q(business__primary_category__module__iexact=sector)
                | Q(category__name__iexact=sector)
            )
    if province:
        sqs = sqs.filter(Q(business__province__iexact=province) | Q(location__icontains=province))
    if commune:
        sqs = sqs.filter(Q(business__commune__iexact=commune) | Q(location__icontains=commune))
    if tokens:
        cond = Q()
        for token in tokens:
            cond |= field_contains('title', token) | field_contains('description', token) | field_contains('category__name', token)
        sqs = sqs.filter(cond)
    if loc:
        sqs = sqs.filter(
            Q(location__icontains=loc)
            | Q(business__province__icontains=loc)
            | Q(business__commune__icontains=loc)
        )
    for svc in sqs[:40]:
        place = svc.location or (svc.business.province if svc.business_id else '')
        hay = f'{svc.title} {svc.description} {svc.category.name if svc.category_id else ""} {place}'
        score = _score_text(hay, tokens or [fold(loc)], loc) + int(float(svc.reviews_count or 0) > 0)
        services.append({
            'kind': 'service',
            'id': str(svc.id),
            'title': svc.title,
            'subtitle': svc.business.name if svc.business_id else 'Professionnel',
            'location': place,
            'province': svc.business.province if svc.business_id else '',
            'commune': svc.business.commune if svc.business_id else '',
            'price': float(svc.price) if svc.price is not None else None,
            'currency': 'BIF',
            'rating': float(svc.rating or 0) or None,
            'reviews_count': int(svc.reviews_count or 0),
            'available': bool(svc.availability.strip()),
            'availability': svc.availability,
            'sector': svc.business.primary_category.module if svc.business_id and svc.business.primary_category_id else ModuleKey.SERVICES,
            'score': score,
            'href': _href_for_business(svc.business) if svc.business_id else '/services',
        })
        if svc.business_id:
            _apply_near(services[-1], origin, svc.business.latitude, svc.business.longitude)

    professionals = []
    dqs = DoctorProfile.objects.filter(is_active=True, hospital__is_active=True, hospital__verification_status='APPROVED').select_related('user', 'hospital').prefetch_related('specialties')
    if sector and sector != ModuleKey.HOSPITAL:
        dqs = dqs.none()
    if province:
        dqs = dqs.filter(hospital__province__iexact=province)
    if commune:
        dqs = dqs.filter(hospital__commune__iexact=commune)
    if tokens:
        cond = Q()
        for token in tokens:
            cond |= (
                field_contains('user__first_name', token)
                | field_contains('user__last_name', token)
                | field_contains('specialties__name', token)
                | field_contains('hospital__name', token)
            )
        dqs = dqs.filter(cond).distinct()
    if loc:
        dqs = dqs.filter(Q(hospital__province__icontains=loc) | Q(hospital__commune__icontains=loc))
    for doctor in dqs[:40]:
        specs = ', '.join(s.name for s in doctor.specialties.all()[:3])
        user = doctor.user
        title = f'{user.first_name} {user.last_name}'.strip() or user.email
        hay = f'{title} {specs} {doctor.hospital.name}'
        professionals.append({
            'kind': 'professional',
            'id': str(doctor.id),
            'title': title,
            'subtitle': specs or 'Professionnel de santé',
            'location': ', '.join(p for p in [doctor.hospital.commune, doctor.hospital.province] if p),
            'province': doctor.hospital.province,
            'commune': doctor.hospital.commune,
            'price': float(doctor.consultation_fee) if doctor.consultation_fee else None,
            'currency': doctor.consultation_fee_currency or 'BIF',
            'available': doctor.is_accepting_new_patients,
            'rating': None,
            'sector': ModuleKey.HOSPITAL,
            'score': _score_text(hay, tokens or [fold(loc)], loc),
            'href': f'/hospitals/{doctor.hospital_id}',
        })
        _apply_near(professionals[-1], origin, doctor.hospital.latitude, doctor.hospital.longitude)

    programs = []
    if tokens:
        from education.models import EducationProgram, PublicationStatus
        pqs = EducationProgram.objects.filter(
            is_public=True, is_active=True,
            business__education_profile__publication_status=PublicationStatus.PUBLISHED,
            business__is_active=True,
        ).select_related('business')
        cond = Q()
        for token in tokens:
            cond |= field_contains('title', token) | field_contains('domain', token) | field_contains('business__name', token)
        pqs = pqs.filter(cond)
        if loc:
            pqs = pqs.filter(Q(business__province__icontains=loc) | Q(business__commune__icontains=loc))
        for program in pqs[:40]:
            hay = f'{program.title} {program.domain} {program.degree_awarded} {program.business.name}'
            programs.append({
                'kind': 'program',
                'id': str(program.id),
                'title': program.title,
                'subtitle': program.business.name,
                'location': ', '.join(p for p in [program.business.commune, program.business.province] if p),
                'province': program.business.province,
                'commune': program.business.commune,
                'available': True,
                'sector': ModuleKey.EDUCATION,
                'score': _score_text(hay, tokens or [fold(loc)], loc),
                'href': f'/education/establishment/{program.business_id}',
            })
            _apply_near(programs[-1], origin, program.business.latitude, program.business.longitude)

    jobs = []
    offers = Offer.objects.filter(
        status='OPEN',
        business__is_active=True,
        business__verification_status='APPROVED',
    ).filter(Q(deadline__isnull=True) | Q(deadline__gte=timezone.now())).select_related('business', 'business__primary_category')
    if tokens:
        cond = Q()
        for token in tokens:
            cond |= field_contains('title', token) | field_contains('description', token) | field_contains('business__name', token)
        offers = offers.filter(cond)
    if loc:
        offers = offers.filter(Q(location__icontains=loc) | Q(business__province__icontains=loc) | Q(business__commune__icontains=loc))
    if province:
        offers = offers.filter(business__province__iexact=province)
    if commune:
        offers = offers.filter(business__commune__iexact=commune)
    if sector and sector != 'jobs':
        offers = offers.filter(business__primary_category__module__iexact=sector)
    for offer in offers[:40]:
        place = offer.location or ', '.join(p for p in (offer.business.commune, offer.business.province) if p)
        hay = f'{offer.title} {offer.description} {offer.business.name} {place}'
        jobs.append({
            'kind': 'job',
            'id': str(offer.id),
            'title': offer.title,
            'subtitle': f'{offer.business.name} · {offer.get_offer_type_display()}',
            'location': place,
            'province': offer.business.province,
            'commune': offer.business.commune,
            'available': True,
            'salary_range': offer.salary_range,
            'sector': offer.business.primary_category.module if offer.business.primary_category_id else '',
            'score': _score_text(hay, tokens or [fold(loc)], loc),
            'href': f'/jobs?q={quote(offer.title)}',
        })
        _apply_near(jobs[-1], origin, offer.business.latitude, offer.business.longitude)

    appointments = []
    if not sector or sector == ModuleKey.HOSPITAL:
        from hospital.models import AppointmentSlot

        slot_qs = AppointmentSlot.objects.filter(
            is_active=True,
            status='OPEN',
            slot_date__gte=timezone.localdate(),
            hospital__is_active=True,
            hospital__verification_status='APPROVED',
            doctor__is_active=True,
            doctor__is_public_directory=True,
        ).select_related('hospital', 'doctor', 'service').annotate(
            booked=Count('appointments', filter=~Q(appointments__status='CANCELLED')),
        )
        if province:
            slot_qs = slot_qs.filter(hospital__province__iexact=province)
        if commune:
            slot_qs = slot_qs.filter(hospital__commune__iexact=commune)
        if loc:
            slot_qs = slot_qs.filter(Q(hospital__province__icontains=loc) | Q(hospital__commune__icontains=loc))
        if tokens:
            cond = Q()
            for token in tokens:
                cond |= field_contains('title', token) | field_contains('hospital__name', token) | field_contains('doctor__user__first_name', token) | field_contains('doctor__user__last_name', token)
            slot_qs = slot_qs.filter(cond)
        for slot in slot_qs[:40]:
            remaining = max(0, slot.max_patients - slot.booked)
            if remaining <= 0:
                continue
            doctor_name = slot.doctor.user.get_full_name()
            place = ', '.join(p for p in (slot.hospital.commune, slot.hospital.province) if p)
            hay = f'{slot.title} {slot.hospital.name} {doctor_name} {slot.service.name if slot.service_id else ""}'
            slot_price = (
                float(slot.service.indicative_cost)
                if slot.service_id and slot.service.indicative_cost
                else float(slot.doctor.consultation_fee) if slot.doctor.consultation_fee else None
            )
            slot_currency = (
                slot.service.currency
                if slot.service_id and slot.service.indicative_cost
                else slot.doctor.consultation_fee_currency or 'BIF'
            )
            appointments.append({
                'kind': 'appointment',
                'id': str(slot.id),
                'title': slot.title,
                'subtitle': f'{slot.hospital.name} · {doctor_name}',
                'location': place,
                'province': slot.hospital.province,
                'commune': slot.hospital.commune,
                'price': slot_price,
                'currency': slot_currency,
                'available': remaining > 0,
                'availability': f'{slot.slot_date:%d/%m/%Y} · {slot.start_time:%H:%M} · {remaining} place(s)',
                'sector': ModuleKey.HOSPITAL,
                'score': _score_text(hay, tokens or [fold(loc)], loc),
                'href': f'/hospital/book-appointment?hospital={slot.hospital_id}',
            })
            _apply_near(appointments[-1], origin, slot.hospital.latitude, slot.hospital.longitude)

    rooms = []
    if not sector or sector == ModuleKey.HOTEL:
        from hotel.models import Room, RoomType

        room_types = RoomType.objects.filter(
            is_active=True,
            hotel__is_active=True,
            hotel__verification_status='APPROVED',
            hotel__room_types__is_active=True,
        ).select_related('hotel', 'hotel__primary_category').distinct()
        if province:
            room_types = room_types.filter(hotel__province__iexact=province)
        if commune:
            room_types = room_types.filter(hotel__commune__iexact=commune)
        if loc:
            room_types = room_types.filter(Q(hotel__province__icontains=loc) | Q(hotel__commune__icontains=loc))
        if tokens:
            cond = Q()
            for token in tokens:
                cond |= field_contains('name', token) | field_contains('description', token) | field_contains('hotel__name', token)
            room_types = room_types.filter(cond)
        for room_type in room_types[:40]:
            room = Room.objects.filter(
                room_type=room_type,
                hotel=room_type.hotel,
                is_active=True,
                operational_status='AVAILABLE',
                housekeeping_status__in=('READY', 'CLEAN'),
            ).first()
            if not room:
                continue
            place = ', '.join(p for p in (room_type.hotel.commune, room_type.hotel.province) if p)
            hay = f'{room_type.name} {room_type.description} {room_type.hotel.name}'
            rooms.append({
                'kind': 'room',
                'id': str(room.id),
                'title': room_type.name,
                'subtitle': room_type.hotel.name,
                'location': place,
                'province': room_type.hotel.province,
                'commune': room_type.hotel.commune,
                'price': float(room_type.base_price) if room_type.base_price else None,
                'currency': 'BIF',
                'available': True,
                'availability': 'Disponible · dates de séjour à confirmer',
                'sector': ModuleKey.HOTEL,
                'score': _score_text(hay, tokens or [fold(loc)], loc),
                'href': f'/hotels/{room_type.hotel_id}/rooms/{room.id}',
            })
            _apply_near(rooms[-1], origin, room_type.hotel.latitude, room_type.hotel.longitude)

    origin = None if loc else _origin(near_lat, near_lng)
    filter_values = {
        'province': province,
        'commune': commune,
        'available': available,
        'min_price': _number(min_price),
        'max_price': _number(max_price),
        'min_rating': _number(min_rating),
        'max_distance': _number(max_distance),
    }

    def top(rows):
        rows = [r for r in rows if r['score'] > 0 or can_browse]
        rows = [r for r in rows if _row_matches_filters(
            r,
            province=province,
            commune=commune,
            available=available,
            min_price=filter_values['min_price'],
            max_price=filter_values['max_price'],
            min_rating=filter_values['min_rating'],
            max_distance=filter_values['max_distance'],
            origin=origin,
        )]
        rows.sort(key=lambda r: r['score'], reverse=True)
        return rows[:limit]

    return {
        'q': q,
        'location': loc,
        'near': bool(origin),
        'tokens': tokens,
        'filters': filter_values | {'sector': sector},
        'filter_options': _filter_options(),
        'groups': {
            'businesses': top(businesses),
            'products': top(products),
            'services': top(services + programs),
            'professionals': top(professionals),
            'appointments': top(appointments),
            'rooms': top(rooms),
            'jobs': top(jobs),
        },
    }


def _pharmacy_products(model, fk, tokens, loc, origin=None, province='', commune='', sector=''):
    qs = model.objects.filter(status='ACTIVE').select_related(fk)
    if sector:
        qs = qs.filter(**{f'{fk}__primary_category__module__iexact': sector})
    if province:
        qs = qs.filter(**{f'{fk}__province__iexact': province})
    if commune:
        qs = qs.filter(**{f'{fk}__commune__iexact': commune})
    if tokens:
        cond = Q()
        for token in tokens:
            cond |= field_contains('name', token) | field_contains('active_ingredient', token) | field_contains(f'{fk}__name', token)
        qs = qs.filter(cond)
    if loc:
        qs = qs.filter(Q(**{f'{fk}__province__icontains': loc}) | Q(**{f'{fk}__commune__icontains': loc}))
    rows = []
    for item in qs[:40]:
        biz = getattr(item, fk)
        path = 'pharmacy' if fk == 'retail_business' else 'catalog'
        hay = f'{item.name} {item.active_ingredient} {biz.name}'
        rows.append({
            'kind': 'product',
            'id': str(item.id),
            'title': item.name,
            'subtitle': biz.name,
            'location': ', '.join(p for p in [biz.commune, biz.province] if p),
            'province': biz.province,
            'commune': biz.commune,
            'price': float(getattr(item, 'price', 0) or 0),
            'currency': 'BIF',
            'available': True,
            'sector': biz.primary_category.module if biz.primary_category_id else '',
            'rating': None,
            'score': _score_text(hay, tokens or [fold(loc)], loc),
            'href': f'/businesses/{biz.id}/{path}',
        })
        _apply_near(rows[-1], origin, biz.latitude, biz.longitude)
    return rows


def _location_rows(text: str, limit: int = 4) -> list[dict]:
    from locations.models import Commune, Province

    needle = fold(text)
    if len(needle) < 2:
        return []
    rows = []
    for prov in Province.objects.filter(is_active=True).only('name'):
        if needle in fold(prov.name):
            rows.append({'kind': 'location', 'label': prov.name, 'detail': 'Province', 'location': prov.name, 'href': '', 'q': prov.name})
    for commune in Commune.objects.filter(is_active=True).select_related('province').only('name', 'province__name'):
        if needle in fold(commune.name):
            province = commune.province.name if commune.province_id else ''
            rows.append({
                'kind': 'location',
                'label': commune.name,
                'detail': province or 'Commune',
                'location': province,
                'href': '',
                'q': commune.name,
            })
        if len(rows) >= limit:
            break
    return rows[:limit]


def suggest(q: str = '', place: str = '', limit: int = 8, near_lat=None, near_lng=None) -> list[dict]:
    if place and not (q or '').strip():
        return _location_rows(place, limit)
    text = fold(q)
    if len(text) < 2:
        return []
    catalog = search_catalog(q, limit=3, near_lat=near_lat, near_lng=near_lng)
    rows = []
    seen = set()
    for key in ('businesses', 'products', 'services', 'professionals', 'appointments', 'rooms', 'jobs'):
        for item in catalog['groups'][key]:
            marker = (item.get('kind'), item.get('id'))
            if marker in seen:
                continue
            seen.add(marker)
            rows.append({
                'kind': item.get('kind') or key[:-1],
                'label': item['title'],
                'detail': item.get('subtitle') or '',
                'location': item.get('location') or '',
                'href': item.get('href') or '',
                'q': item['title'],
            })
    for loc in _location_rows(q, 3):
        marker = ('location', loc['label'])
        if marker in seen:
            continue
        seen.add(marker)
        rows.append(loc)
    return rows[:limit]


def _empty_groups():
    return {
        'businesses': [],
        'products': [],
        'services': [],
        'professionals': [],
        'appointments': [],
        'rooms': [],
        'jobs': [],
    }


from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


class PublicSearchView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        q = request.query_params.get('q') or ''
        location = request.query_params.get('location') or ''
        return Response(search_catalog(
            q, location,
            near_lat=request.query_params.get('lat'),
            near_lng=request.query_params.get('lng'),
            province=request.query_params.get('province') or '',
            commune=request.query_params.get('commune') or '',
            sector=request.query_params.get('sector') or '',
            available=(request.query_params.get('available') or '').lower() in ('1', 'true', 'yes'),
            min_price=request.query_params.get('min_price'),
            max_price=request.query_params.get('max_price'),
            min_rating=request.query_params.get('min_rating'),
            max_distance=request.query_params.get('max_distance'),
        ))


class PublicTrendingView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response(trending_establishments())


class PublicSearchSuggestView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        q = request.query_params.get('q') or ''
        place = request.query_params.get('place') or ''
        return Response(suggest(
            q, place,
            near_lat=request.query_params.get('lat'),
            near_lng=request.query_params.get('lng'),
        ))
