"""Paiement BurundiPay des commandes restaurant (mêmes conventions que
les réservations hôtel : initiation, confirmation stub, synchro live)."""
from django.utils import timezone


def restaurant_merchant_account(restaurant) -> str:
    if not restaurant:
        return 'RESTAURANT_MERCHANT'
    configured = (getattr(restaurant, 'burundipay_merchant_account', None) or '').strip()
    if configured:
        return configured
    return f'RESTO-{str(restaurant.id).replace("-", "")[:10].upper()}'


def _order_amount(order) -> int:
    try:
        return int(round(float(order.total_amount or 0)))
    except (TypeError, ValueError):
        return 0


def _settled(order) -> bool:
    return order.payment_status in ('PAID', 'WAIVED')


def initiate_order_payment(order, payer_phone: str) -> dict:
    from businesses import burundipay

    if _settled(order):
        return {
            'ok': True, 'already_paid': True,
            'message': 'Commande déjà payée.', 'order': order,
        }
    amount = _order_amount(order)
    if amount <= 0:
        order.payment_status = 'PAID'
        order.paid_at = timezone.now()
        order.save(update_fields=['payment_status', 'paid_at', 'updated_at'])
        return {
            'ok': True, 'already_paid': True,
            'message': 'Aucun montant à payer.', 'order': order,
        }

    merchant = restaurant_merchant_account(order.restaurant)
    result = burundipay.initiate_collection(
        amount_bif=amount,
        payer_phone=payer_phone,
        external_id=f'ord-{order.id}',
        description=f'Commande {order.reference} — {order.restaurant.name}',
        merchant=merchant,
    )
    order.payer_phone = burundipay.normalize_phone(payer_phone)
    order.payment_provider_reference = result.get('provider_reference') or ''
    if result.get('ok'):
        order.payment_status = result.get('status') or 'AWAITING_PIN'
        order.payment_note = ''
    else:
        order.payment_status = 'FAILED'
        order.payment_note = result.get('message') or 'Échec initiation BurundiPay'
    order.save(update_fields=[
        'payer_phone', 'payment_provider_reference', 'payment_status',
        'payment_note', 'updated_at',
    ])
    return {
        'ok': bool(result.get('ok')),
        'already_paid': False,
        'message': result.get('message') or '',
        'stub_mode': burundipay.is_stub_mode(),
        'provider_reference': order.payment_provider_reference,
        'amount_bif': amount,
        'currency': order.currency or 'BIF',
        'order': order,
    }


def _mark_paid(order, note: str):
    order.payment_status = 'PAID'
    order.paid_at = timezone.now()
    order.payment_note = note
    if not (order.payer_phone or '').strip():
        order.payer_phone = '25700000000'
    order.save(update_fields=[
        'payment_status', 'paid_at', 'payment_note', 'payer_phone', 'updated_at',
    ])


def confirm_order_payment_stub(order) -> dict:
    """Confirmation manuelle en mode stub ; en live, synchro du statut."""
    from businesses import burundipay

    if not burundipay.is_stub_mode():
        return sync_order_payment_status(order)
    if _settled(order):
        return {'ok': True, 'message': 'Déjà payé.', 'order': order}
    if order.payment_status not in ('AWAITING_PIN', 'UNPAID', 'FAILED'):
        return {
            'ok': False,
            'message': f'Statut paiement incompatible: {order.payment_status}',
            'order': order,
        }
    _mark_paid(order, 'Paiement confirmé (simulation BurundiPay)')
    return {'ok': True, 'message': 'Paiement commande confirmé (simulation).', 'order': order}


def sync_order_payment_status(order) -> dict:
    """Live : interroge BurundiPay et marque PAID / FAILED si le statut a changé."""
    from businesses import burundipay

    if _settled(order):
        return {'ok': True, 'message': 'Déjà payé.', 'order': order}
    if not order.payment_provider_reference and not order.id:
        return {
            'ok': False,
            'message': 'Aucun paiement initié pour cette commande.',
            'order': order,
        }
    result = burundipay.check_collection_status(
        provider_reference=order.payment_provider_reference or '',
        external_id=f'ord-{order.id}',
    )
    status_value = str(result.get('status') or '').upper()
    if result.get('provider_reference') and not order.payment_provider_reference:
        order.payment_provider_reference = result['provider_reference']

    if status_value == 'PAID':
        _mark_paid(order, (result.get('message') or 'Confirmé via BurundiPay')[:255])
        if result.get('provider_reference'):
            order.payment_provider_reference = result['provider_reference']
            order.save(update_fields=['payment_provider_reference', 'updated_at'])
        return {'ok': True, 'message': 'Paiement confirmé via Burundipay.', 'order': order}

    if status_value == 'FAILED':
        order.payment_status = 'FAILED'
        order.payment_note = (result.get('message') or 'Échec BurundiPay')[:255]
        order.save(update_fields=[
            'payment_status', 'payment_note', 'payment_provider_reference', 'updated_at',
        ])
        return {'ok': False, 'message': order.payment_note, 'order': order}

    order.payment_status = 'AWAITING_PIN'
    order.payment_note = (result.get('message') or 'En attente validation client')[:255]
    order.save(update_fields=[
        'payment_status', 'payment_note', 'payment_provider_reference', 'updated_at',
    ])
    return {
        'ok': False,
        'message': result.get('message') or 'Paiement encore en attente. Le client doit valider sur BurundiPay.',
        'order': order,
    }
