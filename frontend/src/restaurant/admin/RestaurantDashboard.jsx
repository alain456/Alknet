import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import restaurantService, { listOf } from '../restaurantService';
import { Empty, Panel, RestaurantPage, StatCard } from '../ui';

const STATUS_LABEL = {
  PENDING: 'En attente',
  CONFIRMED: 'Confirmée',
  REFUSED: 'Refusée',
  CANCELLED: 'Annulée',
};

function whenLabel(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString('fr-FR', { dateStyle: 'short', timeStyle: 'short' });
}

export default function RestaurantDashboard() {
  const [stats, setStats] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    restaurantService.dashboard()
      .then(setStats)
      .catch((err) => setError(err.message || 'Tableau de bord indisponible'));
  }, []);

  if (error) return <p className="text-error">{error}</p>;
  if (!stats) return <p className="text-ink-muted">Chargement…</p>;

  const recent = listOf(stats.recent);

  // Compter les statuts pour les badges
  const statusCounts = {
    pending: 0,
    confirmed: 0,
    refused: 0,
    cancelled: 0,
  };
  recent.forEach((row) => {
    const status = row.status || 'PENDING';
    if (status in statusCounts) statusCounts[status] += 1;
  });

  return (
    <RestaurantPage
      title={stats.name || 'Espace restauration'}
      subtitle="Menu, tables et demandes de réservation — gestion restaurant, café, bar, traiteur"
      className="min-h-screen bg-white dark:bg-gray-900"
    >
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <Link to="/restaurant/bookings">
          <StatCard label="Demandes en attente" value={statusCounts.pending} />
        </Link>
        <Link to="/restaurant/bookings">
          <StatCard label="Confirmées (7 j)" value={statusCounts.confirmed} />
        </Link>
        <Link to="/restaurant/menu">
          <StatCard label="Plats au menu" value={stats.menu_items ?? 0} />
        </Link>
        <StatCard label="Réservations du jour" value={stats.today_covers ?? 0} />
      </div>
      <Panel>
        <div className="flex items-center justify-between gap-2 mb-3">
          <h2 className="text-lg font-extrabold text-ink">Dernières demandes</h2>
          <Link to="/restaurant/bookings" className="text-sm font-bold text-accent hover:underline">
            Voir tout
          </Link>
        </div>
        {recent.length === 0 ? (
          <Empty className="py-8 text-center">Aucune réservation de table pour le moment.</Empty>
        ) : (
          <div className="space-y-3">
            {recent.map((row) => (
              <div key={row.id} className="p-3 border rounded-lg hover:bg-amber-50 transition-colors">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="font-medium text-amber-600">{row.guest_name}</p>
                    <p className="text-xs text-amber-300">Party de {row.party_size} convives</p>
                  </div>
                  <span className="text-xs font-bold {STATUS_BADGE_COLORS[row.status] || 'text-amber-400'}">
                    {STATUS_LABEL[row.status] || row.status}
                  </span>
                </div>
                <p className="text-xs text-amber-300 mt-1">
                  {whenLabel(row.booked_for)}
                </p>
              </div>
            ))}
          </div>
        )}
      </Panel>
    </RestaurantPage>
  );
}
