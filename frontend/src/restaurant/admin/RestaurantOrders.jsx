import React, { useEffect, useState } from 'react';
import restaurantService, { listOf } from '../restaurantService';
import { btnGhost, btnPrimary, Empty, Panel, RestaurantPage } from '../ui';

const FILTERS = [
  { value: '', label: 'Toutes' },
  { value: 'PENDING', label: 'En attente' },
  { value: 'CONFIRMED', label: 'Confirmées' },
  { value: 'FULFILLED', label: 'Terminées' },
  { value: 'REFUSED', label: 'Refusées' },
  { value: 'CANCELLED', label: 'Annulées' },
];

const STATUS_LABEL = {
  PENDING: 'En attente',
  CONFIRMED: 'Confirmée',
  REFUSED: 'Refusée',
  CANCELLED: 'Annulée',
  FULFILLED: 'Terminée',
};

const PAYMENT_LABEL = {
  UNPAID: 'Non payé',
  AWAITING_PIN: 'PIN en attente',
  PAID: 'Payé',
  FAILED: 'Échec paiement',
  WAIVED: 'Exonéré',
};

function whenLabel(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString('fr-FR', { dateStyle: 'short', timeStyle: 'short' });
}

export default function RestaurantOrders() {
  const [filter, setFilter] = useState('PENDING');
  const [rows, setRows] = useState([]);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState('');

  const load = (status = filter) => {
    restaurantService.orders(status)
      .then((data) => setRows(listOf(data)))
      .catch((err) => setError(err.message || 'Commandes indisponibles'));
  };

  useEffect(() => { load(filter); }, [filter]);

  const act = async (id, fn) => {
    setBusy(id);
    setError('');
    try {
      await fn(id);
      load(filter);
    } catch (err) {
      setError(err.message || 'Action impossible.');
    } finally {
      setBusy('');
    }
  };

  return (
    <RestaurantPage title="Commandes en ligne" subtitle="Validez, préparez et terminez les commandes (à emporter / livraison).">
      {error && <p className="text-error text-sm font-medium">{error}</p>}
      <div className="flex flex-wrap gap-2">
        {FILTERS.map((row) => (
          <button
            key={row.value || 'all'}
            type="button"
            onClick={() => setFilter(row.value)}
            className={`px-3 py-1.5 rounded-lg text-sm font-bold ${
              filter === row.value ? 'bg-accent text-ink' : 'bg-surface text-ink'
            }`}
          >
            {row.label}
          </button>
        ))}
      </div>
      <Panel>
        {rows.length === 0 ? (
          <Empty>Aucune commande dans ce filtre.</Empty>
        ) : (
          <ul className="divide-y divide-border">
            {rows.map((row) => (
              <li key={row.id} className="py-4 space-y-2">
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <div>
                    <p className="font-extrabold text-ink">
                      {row.reference} · {row.guest_name}
                    </p>
                    <p className="text-xs text-ink-muted">
                      {row.fulfillment === 'DELIVERY' ? 'Livraison' : 'À emporter'} · {whenLabel(row.created_at)}
                      {' · '}{PAYMENT_LABEL[row.payment_status] || row.payment_status}
                    </p>
                    {(row.guest_phone || row.guest_email) && (
                      <p className="text-xs text-ink-muted">{[row.guest_phone, row.guest_email].filter(Boolean).join(' · ')}</p>
                    )}
                    {row.delivery_address && (
                      <p className="text-xs text-ink-muted">Adresse : {row.delivery_address}</p>
                    )}
                  </div>
                  <span className="text-xs font-bold text-ink-muted">{STATUS_LABEL[row.status] || row.status}</span>
                </div>
                <ul className="text-sm text-ink-muted space-y-0.5">
                  {(row.items || []).map((item, index) => (
                    <li key={`${item.menu_item}-${index}`}>
                      {item.quantity} × {item.name} — {Number(item.line_total || 0).toLocaleString('fr-FR')} {row.currency}
                    </li>
                  ))}
                </ul>
                <p className="text-sm font-extrabold text-ink">
                  Total : {Number(row.total_amount || 0).toLocaleString('fr-FR')} {row.currency}
                </p>
                {row.notes ? <p className="text-sm text-ink">{row.notes}</p> : null}
                <div className="flex flex-wrap gap-2">
                  {row.status === 'PENDING' && (
                    <>
                      <button type="button" disabled={busy === row.id} className={btnPrimary} onClick={() => act(row.id, restaurantService.confirmOrder)}>
                        Confirmer
                      </button>
                      <button type="button" disabled={busy === row.id} className={btnGhost} onClick={() => act(row.id, restaurantService.refuseOrder)}>
                        Refuser
                      </button>
                    </>
                  )}
                  {row.status === 'CONFIRMED' && (
                    <button type="button" disabled={busy === row.id} className={btnPrimary} onClick={() => act(row.id, restaurantService.fulfillOrder)}>
                      Marquer terminée
                    </button>
                  )}
                  {['PENDING', 'CONFIRMED'].includes(row.status) && (
                    <button type="button" disabled={busy === row.id} className={btnGhost} onClick={() => act(row.id, restaurantService.cancelOrder)}>
                      Annuler
                    </button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </Panel>
    </RestaurantPage>
  );
}
