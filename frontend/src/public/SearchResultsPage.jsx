import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  ArrowRight, BedDouble, Briefcase, Building2, CalendarDays, Filter,
  MapPin, Package, Search, Star, Stethoscope,
} from 'lucide-react';
import api from '../shared/api';
import { visitorPosition } from './visitorPlace';

const GROUPS = [
  { key: 'businesses', label: 'Entreprises', icon: Building2 },
  { key: 'products', label: 'Produits', icon: Package },
  { key: 'services', label: 'Services', icon: Briefcase },
  { key: 'professionals', label: 'Professionnels', icon: Stethoscope },
  { key: 'appointments', label: 'Rendez-vous', icon: CalendarDays },
  { key: 'rooms', label: 'Chambres', icon: BedDouble },
  { key: 'jobs', label: 'Emplois', icon: Briefcase },
];

const FILTER_KEYS = ['province', 'commune', 'sector', 'available', 'min_price', 'max_price', 'min_rating', 'max_distance'];

export default function SearchResultsPage() {
  const [params, setParams] = useSearchParams();
  const q = params.get('q') || '';
  const location = params.get('location') || '';
  const lat = params.get('lat') || '';
  const lng = params.get('lng') || '';
  const province = params.get('province') || '';
  const commune = params.get('commune') || '';
  const sector = params.get('sector') || '';
  const available = params.get('available') === '1';
  const minPrice = params.get('min_price') || '';
  const maxPrice = params.get('max_price') || '';
  const minRating = params.get('min_rating') || '';
  const maxDistance = params.get('max_distance') || '';
  const paramsKey = params.toString();
  const [draftQ, setDraftQ] = useState(q);
  const [draftLocation, setDraftLocation] = useState(location);
  const [near, setNear] = useState(lat && lng ? { lat, lng } : null);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [tab, setTab] = useState('all');
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [draftFilters, setDraftFilters] = useState({
    province, commune, sector, available, minPrice, maxPrice, minRating, maxDistance,
  });

  useEffect(() => {
    setDraftQ(q);
    setDraftLocation(location);
  }, [q, location]);

  useEffect(() => {
    setDraftFilters({ province, commune, sector, available, minPrice, maxPrice, minRating, maxDistance });
  }, [province, commune, sector, available, minPrice, maxPrice, minRating, maxDistance]);

  useEffect(() => {
    if (location.trim()) {
      setNear(null);
      return undefined;
    }
    if (lat && lng) {
      setNear({ lat, lng });
      return undefined;
    }
    let cancelled = false;
    visitorPosition().then((point) => {
      if (!cancelled && point) setNear(point);
    });
    return () => { cancelled = true; };
  }, [location, lat, lng]);

  useEffect(() => {
    const activeParams = new URLSearchParams(paramsKey);
    let cancelled = false;
    setLoading(true);
    setError('');
    const qs = new URLSearchParams();
    if (q.trim()) qs.set('q', q.trim());
    if (location.trim()) qs.set('location', location.trim());
    else if (near?.lat != null && near?.lng != null) {
      qs.set('lat', String(near.lat));
      qs.set('lng', String(near.lng));
    }
    FILTER_KEYS.forEach((key) => {
      const value = activeParams.get(key);
      if (value) qs.set(key, value);
    });
    api.get(`businesses/search/?${qs.toString()}`)
      .then((payload) => { if (!cancelled) setData(payload); })
      .catch((err) => { if (!cancelled) setError(err.message || 'Recherche impossible'); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [q, location, near, paramsKey]);

  const submit = async (event) => {
    event.preventDefault();
    const next = new URLSearchParams(params);
    if (draftQ.trim()) next.set('q', draftQ.trim());
    else next.delete('q');
    if (draftLocation.trim()) {
      next.set('location', draftLocation.trim());
      next.delete('lat');
      next.delete('lng');
      next.delete('max_distance');
    } else {
      next.delete('location');
      const point = near || await visitorPosition();
      if (point) {
        next.set('lat', String(point.lat));
        next.set('lng', String(point.lng));
      }
    }
    setTab('all');
    setParams(next);
  };

  const applyFilters = (event) => {
    event.preventDefault();
    const next = new URLSearchParams(params);
    const values = {
      province: draftFilters.province,
      commune: draftFilters.commune,
      sector: draftFilters.sector,
      available: draftFilters.available ? '1' : '',
      min_price: draftFilters.minPrice,
      max_price: draftFilters.maxPrice,
      min_rating: draftFilters.minRating,
      max_distance: draftFilters.maxDistance,
    };
    Object.entries(values).forEach(([key, value]) => {
      if (value) next.set(key, String(value));
      else next.delete(key);
    });
    setTab('all');
    setParams(next);
  };

  const clearFilters = () => {
    const next = new URLSearchParams(params);
    FILTER_KEYS.forEach((key) => next.delete(key));
    setDraftFilters({ province: '', commune: '', sector: '', available: false, minPrice: '', maxPrice: '', minRating: '', maxDistance: '' });
    setTab('all');
    setParams(next);
  };

  const counts = Object.fromEntries(GROUPS.map(({ key }) => [key, data?.groups?.[key]?.length || 0]));
  const total = Object.values(counts).reduce((sum, n) => sum + n, 0);
  const visibleGroups = GROUPS.filter(({ key }) => counts[key] > 0 && (tab === 'all' || tab === key));
  const activeFilterCount = FILTER_KEYS.filter((key) => params.has(key)).length;
  const filterOptions = data?.filter_options || { provinces: [], communes: [], sectors: [] };
  const canFilterDistance = Boolean(near && !location.trim());
  const hasSearch = Boolean(q || location || activeFilterCount || near);

  return (
    <div className="min-h-[calc(100vh-4rem)] bg-surface">
      <div className="bg-surface border-b border-border">
        <div className="max-w-5xl mx-auto px-4 py-8">
          <p className="text-xs font-bold uppercase tracking-wider text-primary mb-2">Recherche</p>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-ink mb-5">
            {q ? `Résultats pour « ${q} »` : 'Que cherchez-vous ?'}
          </h1>
          <form onSubmit={submit} className="hero-search bg-white p-2 rounded-2xl shadow-sm flex flex-col sm:flex-row sm:items-center gap-2 border border-border">
            <div className="flex-1 flex items-center gap-2 px-3 min-w-0">
              <Search className="w-5 h-5 text-accent shrink-0" />
              <input
                value={draftQ}
                onChange={(e) => setDraftQ(e.target.value)}
                placeholder="Tapez votre recherche ici..."
                className="hero-search-input w-full py-2.5 outline-none text-base font-medium bg-transparent border-0"
              />
            </div>
            <div className="sm:w-52 flex items-center gap-2 px-3 sm:border-l border-border">
              <MapPin className="w-5 h-5 text-accent shrink-0" />
              <input
                value={draftLocation}
                onChange={(event) => {
                  setDraftLocation(event.target.value);
                  setDraftFilters((current) => ({ ...current, maxDistance: '' }));
                }}
                placeholder="Lieu"
                className="hero-search-input w-full py-2.5 outline-none text-base font-medium bg-transparent border-0"
              />
            </div>
            <button type="submit" className="bg-primary hover:opacity-95 text-white font-bold px-6 py-2.5 rounded-xl shrink-0">
              Rechercher
            </button>
          </form>
          <button type="button" onClick={() => setFiltersOpen((open) => !open)} aria-expanded={filtersOpen} className="mt-3 inline-flex items-center gap-2 rounded-lg border border-border bg-white px-3 py-2 text-sm font-semibold text-ink hover:border-primary">
            <Filter className="h-4 w-4 text-primary" /> Filtres {activeFilterCount ? `(${activeFilterCount})` : ''}
          </button>
          {filtersOpen && (
            <form onSubmit={applyFilters} className="mt-3 grid grid-cols-1 gap-3 rounded-xl border border-border bg-white p-4 text-left sm:grid-cols-2 lg:grid-cols-4">
              <label className="text-xs font-semibold text-ink-muted">
                Province
                <select value={draftFilters.province} onChange={(event) => setDraftFilters((current) => ({ ...current, province: event.target.value, commune: '' }))} className="mt-1.5 w-full rounded-lg border border-border bg-white px-3 py-2 text-sm text-ink">
                  <option value="">Toutes</option>
                  {filterOptions.provinces.map((value) => <option key={value} value={value}>{value}</option>)}
                </select>
              </label>
              <label className="text-xs font-semibold text-ink-muted">
                Commune
                <select value={draftFilters.commune} onChange={(event) => setDraftFilters((current) => ({ ...current, commune: event.target.value }))} className="mt-1.5 w-full rounded-lg border border-border bg-white px-3 py-2 text-sm text-ink">
                  <option value="">Toutes</option>
                  {filterOptions.communes.map((value) => <option key={value} value={value}>{value}</option>)}
                </select>
              </label>
              <label className="text-xs font-semibold text-ink-muted">
                Secteur
                <select value={draftFilters.sector} onChange={(event) => setDraftFilters((current) => ({ ...current, sector: event.target.value }))} className="mt-1.5 w-full rounded-lg border border-border bg-white px-3 py-2 text-sm text-ink">
                  <option value="">Tous</option>
                  {filterOptions.sectors.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
                </select>
              </label>
              <label className="text-xs font-semibold text-ink-muted">
                Note minimum
                <select value={draftFilters.minRating} onChange={(event) => setDraftFilters((current) => ({ ...current, minRating: event.target.value }))} className="mt-1.5 w-full rounded-lg border border-border bg-white px-3 py-2 text-sm text-ink">
                  <option value="">Toutes les notes</option>
                  {[3, 4, 4.5].map((value) => <option key={value} value={value}>{value}+ / 5</option>)}
                </select>
              </label>
              <label className="text-xs font-semibold text-ink-muted">
                Prix minimum (BIF)
                <input type="number" min="0" step="1000" value={draftFilters.minPrice} onChange={(event) => setDraftFilters((current) => ({ ...current, minPrice: event.target.value }))} className="mt-1.5 w-full rounded-lg border border-border bg-white px-3 py-2 text-sm text-ink" />
              </label>
              <label className="text-xs font-semibold text-ink-muted">
                Prix maximum (BIF)
                <input type="number" min="0" step="1000" value={draftFilters.maxPrice} onChange={(event) => setDraftFilters((current) => ({ ...current, maxPrice: event.target.value }))} className="mt-1.5 w-full rounded-lg border border-border bg-white px-3 py-2 text-sm text-ink" />
              </label>
              <label className="text-xs font-semibold text-ink-muted">
                Distance maximum (km)
                <input type="number" min="1" max="500" step="1" disabled={!canFilterDistance} value={draftFilters.maxDistance} onChange={(event) => setDraftFilters((current) => ({ ...current, maxDistance: event.target.value }))} className="mt-1.5 w-full rounded-lg border border-border bg-white px-3 py-2 text-sm text-ink disabled:bg-surface disabled:text-ink-faint" />
                {!canFilterDistance ? <span className="mt-1 block font-normal">Disponible avec la géolocalisation activée.</span> : null}
              </label>
              <label className="flex min-h-10 items-center gap-2 self-end text-sm font-medium text-ink">
                <input type="checkbox" checked={draftFilters.available} onChange={(event) => setDraftFilters((current) => ({ ...current, available: event.target.checked }))} className="h-4 w-4 accent-primary" />
                Disponibles maintenant
              </label>
              <div className="flex items-end gap-2 sm:col-span-2 lg:col-span-4">
                <button type="submit" className="rounded-lg bg-primary px-4 py-2 text-sm font-bold text-white hover:opacity-95">Appliquer les filtres</button>
                <button type="button" onClick={clearFilters} className="rounded-lg border border-border px-4 py-2 text-sm font-semibold text-ink hover:bg-surface">Effacer</button>
              </div>
            </form>
          )}
        </div>
      </div>

      <div className="max-w-5xl mx-auto px-4 py-8 pb-16 space-y-8">
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setTab('all')}
            className={`px-3.5 py-1.5 rounded-full text-sm font-semibold border ${
              tab === 'all' ? 'bg-accent text-ink border-accent' : 'bg-surface text-ink border-border'
            }`}
          >
            Tout{loading ? '' : ` · ${total}`}
          </button>
          {GROUPS.map(({ key, label }) => (
            <button
              key={key}
              type="button"
              onClick={() => setTab(key)}
              className={`px-3.5 py-1.5 rounded-full text-sm font-semibold border ${
                tab === key ? 'bg-accent text-ink border-accent' : 'bg-surface text-ink border-border'
              }`}
            >
              {label}{loading ? '' : ` · ${counts[key]}`}
            </button>
          ))}
          {data?.location && (
            <span className="text-sm text-ink-muted ml-1">Lieu : {data.location}</span>
          )}
          {!data?.location && data?.near && (
            <span className="text-sm text-ink-muted ml-1">Classé selon votre position</span>
          )}
        </div>

        {error && <p className="text-sm text-red-700 bg-red-50 border border-red-100 rounded-xl px-4 py-3">{error}</p>}
        {loading && <p className="text-primary font-medium">Recherche en cours…</p>}

        {!loading && total === 0 && hasSearch && (
          <div className="bg-surface rounded-3xl border border-border px-6 py-14 text-center">
            <p className="text-lg font-bold text-ink">Aucun résultat</p>
            <p className="text-ink-muted mt-2">Essayez un autre mot ou élargissez le lieu.</p>
          </div>
        )}

        {visibleGroups.map(({ key, label, icon: Icon }) => (
          <section key={key} className="space-y-4">
            <h2 className="text-xl font-extrabold text-ink flex items-center gap-2">
              <span className="w-9 h-9 rounded-xl bg-primary/15 text-primary flex items-center justify-center">
                <Icon className="w-5 h-5" />
              </span>
              {label}
            </h2>
            <ul className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {(data?.groups?.[key] || []).map((row) => (
                <li key={`${row.kind}-${row.id}`}>
                  <Link
                    to={row.href}
                    className="group h-full flex items-start gap-4 rounded-2xl border border-border bg-surface p-5 shadow-sm hover:border-primary hover:shadow-md transition"
                  >
                    <span className="w-11 h-11 rounded-2xl bg-primary/15 text-primary flex items-center justify-center shrink-0">
                      <Icon className="w-5 h-5" />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block font-bold text-ink text-base">{row.title}</span>
                      <span className="block text-sm text-primary mt-0.5">{row.subtitle}</span>
                      {row.location && (
                        <span className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-ink-muted">
                          <MapPin className="w-3.5 h-3.5" /> {row.location}
                        </span>
                      )}
                      {(row.price != null || row.rating || row.availability) && (
                        <span className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs font-medium text-ink-muted">
                          {row.price != null ? <span>{Number(row.price).toLocaleString('fr-BI')} {row.currency || 'BIF'}</span> : null}
                          {row.rating ? <span className="inline-flex items-center gap-1"><Star className="h-3.5 w-3.5 fill-accent text-accent" /> {Number(row.rating).toFixed(1)}{row.reviews_count ? ` (${row.reviews_count})` : ''}</span> : null}
                          {row.availability ? <span>{row.availability}</span> : null}
                          {row.available && !row.availability && ['product', 'job', 'room', 'appointment'].includes(row.kind) ? <span className="text-emerald-700">Disponible</span> : null}
                        </span>
                      )}
                    </span>
                    <ArrowRight className="w-4 h-4 text-primary mt-1 opacity-0 group-hover:opacity-100 transition shrink-0" />
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </div>
  );
}
