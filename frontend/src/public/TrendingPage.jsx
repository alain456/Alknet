import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Building2, MapPin, Star, TrendingUp } from 'lucide-react';
import api from '../shared/api';

function formatDate(value) {
  if (!value) return 'Récemment ajouté';
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? 'Récemment ajouté'
    : `Ajouté le ${date.toLocaleDateString('fr-FR', { day: 'numeric', month: 'long', year: 'numeric' })}`;
}

function EstablishmentCard({ business, popular = false }) {
  return (
    <Link to={business.href} className="group flex h-full flex-col overflow-hidden rounded-lg border border-border bg-white transition hover:-translate-y-0.5 hover:border-primary/50 hover:shadow-md">
      <div className="flex h-36 items-center justify-center bg-surface">
        {business.logo ? (
          <img src={business.logo} alt="" className="h-full w-full object-contain p-4" />
        ) : (
          <Building2 className="h-9 w-9 text-primary/70" />
        )}
      </div>
      <div className="flex flex-1 flex-col p-4">
        <p className="text-xs font-semibold text-primary">{business.category || 'Entreprise'}</p>
        <h3 className="mt-1 truncate font-bold text-ink">{business.name}</h3>
        {business.location ? (
          <p className="mt-2 inline-flex items-center gap-1 text-xs text-ink-muted">
            <MapPin className="h-3.5 w-3.5 shrink-0" /> {business.location}
          </p>
        ) : null}
        <div className="mt-auto flex flex-wrap items-center gap-x-3 gap-y-1 pt-3 text-xs text-ink-muted">
          {popular ? (
            <>
              {business.rating ? <span className="inline-flex items-center gap-1"><Star className="h-3.5 w-3.5 fill-accent text-accent" /> {Number(business.rating).toFixed(1)} ({business.reviews_count})</span> : null}
              {business.activity_count_90d ? <span>{business.activity_count_90d} commande(s) payée(s) · 90 j</span> : null}
            </>
          ) : <span>{formatDate(business.created_at)}</span>}
        </div>
        <span className="mt-3 inline-flex items-center gap-1 text-sm font-bold text-primary">
          Voir l’établissement <ArrowRight className="h-4 w-4 transition group-hover:translate-x-0.5" />
        </span>
      </div>
    </Link>
  );
}

function EstablishmentGrid({ items, loading, emptyLabel, popular = false }) {
  if (loading) {
    return <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">{[1, 2, 3].map((item) => <div key={item} className="h-64 animate-pulse rounded-lg bg-white ring-1 ring-border" />)}</div>;
  }
  if (!items.length) return <p className="rounded-lg border border-border bg-white px-4 py-8 text-center text-sm text-ink-muted">{emptyLabel}</p>;
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {items.map((business) => <EstablishmentCard key={business.id} business={business} popular={popular} />)}
    </div>
  );
}

export default function TrendingPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    api.get('businesses/trending/')
      .then((result) => { if (!cancelled) setData(result); })
      .catch((err) => { if (!cancelled) setError(err.message || 'Impossible de charger les tendances.'); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, []);

  return (
    <main className="min-h-screen bg-surface pb-12 text-ink">
      <header className="border-b border-border bg-white">
        <div className="mx-auto max-w-6xl px-4 py-8 sm:py-10">
          <p className="inline-flex items-center gap-2 text-xs font-bold uppercase text-primary"><TrendingUp className="h-4 w-4" /> Découverte</p>
          <h1 className="mt-2 text-3xl font-extrabold">Tendances au Burundi</h1>
          <p className="mt-2 max-w-2xl text-sm text-ink-muted">Les établissements récemment inscrits et ceux qui suscitent le plus d’activité.</p>
        </div>
      </header>

      <div className="mx-auto max-w-6xl space-y-10 px-4 py-8">
        {error ? <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</p> : null}
        <section>
          <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 className="text-xl font-bold">Récemment ajoutés</h2>
              <p className="mt-1 text-sm text-ink-muted">Établissements approuvés les plus récemment publiés.</p>
            </div>
            <Link to="/businesses" className="text-sm font-bold text-primary hover:underline">Tout l’annuaire</Link>
          </div>
          <EstablishmentGrid items={data?.recent || []} loading={loading} emptyLabel="Aucun établissement récent pour le moment." />
        </section>

        <section>
          <div className="mb-4">
            <h2 className="text-xl font-bold">Populaires</h2>
            <p className="mt-1 text-sm text-ink-muted">Classement basé sur les avis publics de services et les commandes payées des 90 derniers jours.</p>
          </div>
          <EstablishmentGrid items={data?.popular || []} loading={loading} popular emptyLabel="Les établissements apparaîtront ici dès que des avis publics ou des commandes seront enregistrés." />
        </section>
      </div>
    </main>
  );
}
