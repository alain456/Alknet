"""Rôles hôtel pré-définis (PMS) — deux acteurs seulement : Manager et Réceptionniste.

Le propriétaire du compte hôtel agit comme Manager (plein accès PMS via
`effective_hotel_permissions`). Les anciens rôles spécialisés (agent
réservations, gouvernante, agent de ménage, caissier, maintenance,
propriétaire) sont migrés par `seed_hotel_default_roles` : leurs employés
sont réassignés (Manager ou Réceptionniste) puis les rôles sont supprimés.
"""
from .permission_catalog import ALL_HOTEL_CRUD, _codes_for

# Compat : ancien rôle propriétaire (migré vers Manager par le seed).
OWNER_ROLE_NAME = 'Propriétaire'
MANAGER_ROLE_NAME = 'Manager'
RECEPTIONIST_ROLE_NAME = 'Réceptionniste'

_RECEPTIONIST_PERMS = (
    ['hotel.front_desk']
    + _codes_for('stays')
    + _codes_for('guests', ('view', 'create', 'update'))
    + _codes_for('reservations', ('view', 'create', 'update', 'confirm', 'cancel', 'reply'))
    + _codes_for('rooms', ('view', 'update'))
    + _codes_for('room_types', ('view',))
    + _codes_for('rates', ('view',))
    + _codes_for('services', ('view',))
    + ['hotel.housekeeping']
    + _codes_for('housekeeping')
    + ['hotel.maintenance']
    + _codes_for('maintenance', ('view', 'create', 'update'))
    + ['hotel.cashier']
    + _codes_for('cashier')
    + _codes_for('staff', ('view',))
    + _codes_for('reports', ('view',))
)

HOTEL_DEFAULT_ROLES = [
    {
        'name': MANAGER_ROLE_NAME,
        'system_access_level': 'ADMIN_ACCESS',
        'permissions': ['hotel.manage'] + list(ALL_HOTEL_CRUD),
        'description': 'Manager de l’hôtel — administration complète du PMS (tarifs, rôles, personnel, caisse…)',
    },
    {
        'name': RECEPTIONIST_ROLE_NAME,
        'system_access_level': 'RECEPTIONIST_ACCESS',
        'permissions': _RECEPTIONIST_PERMS,
        'description': 'Réceptionniste — réservations, check-in/out, clients, ménage, maintenance courante et encaissements (sans suppression ni administration)',
    },
]

# Anciens noms → nom canonique (renommage si la cible n'existe pas encore)
_LEGACY_ROLE_NAMES = {
    'Manager hôtel': MANAGER_ROLE_NAME,
    'Réception / Front desk': RECEPTIONIST_ROLE_NAME,
    'Reception / Front desk': RECEPTIONIST_ROLE_NAME,
    'Front desk': RECEPTIONIST_ROLE_NAME,
}

_CANONICAL_NAMES = {MANAGER_ROLE_NAME, RECEPTIONIST_ROLE_NAME}


def get_hotel_owner_role(business):
    from businesses.models import BusinessRole
    if not business:
        return None
    return BusinessRole.objects.filter(business=business, name=OWNER_ROLE_NAME).first()


def is_hotel_owner_role(role):
    if not role:
        return False
    name = (getattr(role, 'name', '') or '').strip().lower()
    level = (getattr(role, 'system_access_level', '') or '').upper()
    return name == OWNER_ROLE_NAME.lower() or level == 'OWNER_ACCESS'


def _converge_to_two_actors(business, roles_by_name):
    """Réassigne les employés des anciens rôles puis supprime ces rôles.

    Propriétaire / accès admin → Manager ; tout autre rôle → Réceptionniste.
    """
    from businesses.models import BusinessEmployee, BusinessRole

    obsolete = (
        BusinessRole.objects.filter(business=business)
        .exclude(name__in=_CANONICAL_NAMES)
    )
    for role in list(obsolete):
        level = (getattr(role, 'system_access_level', '') or '').upper()
        if role.name == OWNER_ROLE_NAME or level in ('OWNER_ACCESS', 'ADMIN_ACCESS'):
            target = roles_by_name[MANAGER_ROLE_NAME]
        else:
            target = roles_by_name[RECEPTIONIST_ROLE_NAME]
        BusinessEmployee.objects.filter(business=business, role=role).update(role=target)
        role.delete()


def seed_hotel_default_roles(business, *, reset_permissions=False):
    """
    Crée les deux rôles hôtel (Manager, Réceptionniste) et fait converger
    l'hôtel vers ces deux acteurs (idempotent).

    Par défaut : ne touche JAMAIS aux permissions d'un rôle déjà existant
    (sinon les éditions « Rôles & Permissions » sont écrasées à chaque visite).

    reset_permissions=True : réapplique le catalogue (bouton resync explicite uniquement).
    """
    from businesses.models import BusinessRole

    for old_name, new_name in _LEGACY_ROLE_NAMES.items():
        legacy = BusinessRole.objects.filter(business=business, name=old_name).first()
        if not legacy:
            continue
        if BusinessRole.objects.filter(business=business, name=new_name).exists():
            continue
        legacy.name = new_name
        legacy.save(update_fields=['name'])

    created = 0
    roles = []
    roles_by_name = {}
    for spec in HOTEL_DEFAULT_ROLES:
        role, was_created = BusinessRole.objects.get_or_create(
            business=business,
            name=spec['name'],
            defaults={
                'system_access_level': spec['system_access_level'],
                'permissions': list(spec['permissions']),
            },
        )
        if was_created:
            created += 1
        else:
            desired = list(spec['permissions'])
            current = list(role.permissions or [])
            updates = []

            if not current:
                # Rôle vide (jamais configuré) → catalogue
                role.permissions = desired
                role.system_access_level = spec['system_access_level']
                updates = ['permissions', 'system_access_level']
            elif reset_permissions:
                role.permissions = desired
                role.system_access_level = spec['system_access_level']
                updates = ['permissions', 'system_access_level']
            # sinon : conserver les permissions personnalisées telles quelles

            if updates:
                role.save(update_fields=updates)
        roles.append(role)
        roles_by_name[role.name] = role

    _converge_to_two_actors(business, roles_by_name)
    return created, roles
