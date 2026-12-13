import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ImagePlus } from 'lucide-react';
import restaurantService from '../restaurantService';
import { readImageAsDataUrl } from '../../shared/imageUpload';
import { btnPrimary, fieldClass, Panel, RestaurantPage } from '../ui';

const KINDS = [
  { value: 'RESTAURANT', label: 'Restaurant' },
  { value: 'BAR', label: 'Bar' },
  { value: 'CAFE', label: 'Café' },
  { value: 'TRAITEUR', label: 'Traiteur' },
];

const PRICE_OPTIONS = [
  { value: '', label: 'Non renseigné' },
  { value: '1', label: 'Abordable' },
  { value: '2', label: 'Moyen' },
  { value: '3', label: 'Élevé' },
];

const empty = {
  trade_name: '',
  venue_kind: 'RESTAURANT',
  cuisine_type: '',
  seats: '',
  opening_hours: '',
  opening_hours_structured: {},
  description: '',
  takeaway: false,
  delivery: false,
  reservations_open: true,
  price_range: '',
  gallery: [],
};

const DAY_ROWS = [
  ['mon', 'Lundi'], ['tue', 'Mardi'], ['wed', 'Mercredi'], ['thu', 'Jeudi'],
  ['fri', 'Vendredi'], ['sat', 'Samedi'], ['sun', 'Dimanche'],
];

export default function RestaurantCompany() {
  const [form, setForm] = useState(empty);
  const [meta, setMeta] = useState(null);
  const [error, setError] = useState('');
  const [ok, setOk] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    restaurantService.profile()
      .then((data) => {
        setMeta(data);
        setForm({
          trade_name: data.trade_name || '',
          venue_kind: data.venue_kind || 'RESTAURANT',
          cuisine_type: data.cuisine_type || '',
          seats: data.seats ?? '',
          opening_hours: data.opening_hours || '',
          opening_hours_structured: data.opening_hours_structured || {},
          description: data.description || '',
          takeaway: !!data.takeaway,
          delivery: !!data.delivery,
          reservations_open: data.reservations_open !== false,
          price_range: data.price_range || '',
          gallery: Array.isArray(data.gallery) ? data.gallery.filter(Boolean) : [],
        });
      })
      .catch((err) => setError(err.message || 'Impossible de charger la fiche.'));
  }, []);

  const setField = (key, value) => setForm((prev) => ({ ...prev, [key]: value }));

  const save = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError('');
    setOk('');
    try {
      const payload = {
        ...form,
        seats: form.seats === '' ? null : Number(form.seats),
        gallery: Array.isArray(form.gallery) ? form.gallery.filter(Boolean).slice(0, 8) : [],
      };
      const updated = await restaurantService.updateProfile(payload);
      setOk('Fiche enregistrée. L’annuaire public est à jour.');
      setMeta(updated);
    } catch (err) {
      setError(err.message || 'Enregistrement impossible.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <RestaurantPage
      title="Mon établissement"
      subtitle="Fiche café, bar, traiteur ou restaurant — distincte de l’hôtel."
      actions={meta?.id && meta?.business_id ? (
        <Link to={`/restaurants/${meta.business_id}`} className={`${btnPrimary} inline-flex`}>
          Voir la fiche publique
        </Link>
      ) : null}
    >
      {error && <p className="text-error text-sm font-medium">{error}</p>}
      {ok && <p className="text-sm font-bold text-ink">{ok}</p>}
      <form onSubmit={save} className="space-y-4">
        <Panel className="grid sm:grid-cols-2 gap-4">
          <label className="block text-sm font-bold text-ink">
            Nom affiché
            <input className={`${fieldClass} mt-1`} value={form.trade_name} onChange={(e) => setField('trade_name', e.target.value)} />
          </label>
          <label className="block text-sm font-bold text-ink">
            Type
            <select className={`${fieldClass} mt-1`} value={form.venue_kind} onChange={(e) => setField('venue_kind', e.target.value)}>
              {KINDS.map((row) => <option key={row.value} value={row.value}>{row.label}</option>)}
            </select>
          </label>
          <label className="block text-sm font-bold text-ink">
            Cuisine / spécialité
            <input className={`${fieldClass} mt-1`} value={form.cuisine_type} onChange={(e) => setField('cuisine_type', e.target.value)} />
          </label>
          <label className="block text-sm font-bold text-ink">
            Places assises
            <input type="number" min="0" className={`${fieldClass} mt-1`} value={form.seats} onChange={(e) => setField('seats', e.target.value)} />
          </label>
          <label className="block text-sm font-bold text-ink">
            Gamme de prix
            <select className={`${fieldClass} mt-1`} value={form.price_range} onChange={(e) => setField('price_range', e.target.value)}>
              {PRICE_OPTIONS.map((row) => <option key={row.value || 'none'} value={row.value}>{row.label}</option>)}
            </select>
          </label>
          <div className="sm:col-span-2">
            <p className="text-sm font-bold text-ink flex items-center gap-1.5 mb-1">
              <ImagePlus className="w-4 h-4 text-accent" /> Galerie photos (fiche publique & annuaire)
            </p>
            <p className="text-xs text-ink-muted mb-2">
              La 1ʳᵉ photo sert de couverture. Max 8 photos.
            </p>
            <div className="flex flex-wrap gap-2 mb-2">
              {(form.gallery || []).map((src, i) => (
                <div key={`${i}-${src.slice(0, 24)}`} className="relative w-16 h-16 rounded-xl overflow-hidden border-2 border-accent">
                  <img src={src} alt="" className="w-full h-full object-cover" />
                  <button
                    type="button"
                    title="Retirer"
                    onClick={() => setField('gallery', (form.gallery || []).filter((_, idx) => idx !== i))}
                    className="absolute top-0.5 right-0.5 w-5 h-5 rounded-full bg-alert text-white text-xs font-bold leading-none"
                  >
                    ×
                  </button>
                </div>
              ))}
            </div>
            {(form.gallery || []).length < 8 && (
              <label className="inline-flex items-center gap-2 px-3 py-2 rounded-xl border-2 border-accent bg-primary/5 text-xs font-bold text-ink cursor-pointer hover:bg-primary/10">
                <ImagePlus className="w-4 h-4 text-accent" />
                Ajouter une photo
                <input
                  type="file"
                  accept="image/*"
                  className="hidden"
                  onChange={async (e) => {
                    const file = e.target.files?.[0];
                    e.target.value = '';
                    if (!file) return;
                    try {
                      const dataUrl = await readImageAsDataUrl(file, { maxSide: 1400, quality: 0.78 });
                      setField('gallery', [...(form.gallery || []), dataUrl].slice(0, 8));
                      setError('');
                    } catch (ex) {
                      setError(ex.message || 'Image invalide.');
                    }
                  }}
                />
              </label>
            )}
          </div>
          <label className="sm:col-span-2 block text-sm font-bold text-ink">
            Horaires (texte libre — utilisé seulement sans horaires par jour ci-dessous)
            <input className={`${fieldClass} mt-1`} placeholder="Ex. Lun–Dim 11:00–22:00" value={form.opening_hours} onChange={(e) => setField('opening_hours', e.target.value)} />
          </label>
          <div className="sm:col-span-2">
            <p className="text-sm font-bold mb-1">
              Horaires par jour
              <span className="block text-xs font-semibold text-ink-muted">
                Ils alimentent le badge « ouvert / fermé » sur la fiche publique et valident les réservations de table en ligne.
              </span>
            </p>
            <div className="space-y-1.5">
              {DAY_ROWS.map(([key, label]) => {
                const entry = (form.opening_hours_structured || {})[key];
                const setDay = (patch) => {
                  const next = { ...(form.opening_hours_structured || {}) };
                  if (patch === null) delete next[key];
                  else next[key] = { open: '11:00', close: '22:00', ...(entry || {}), ...patch };
                  setField('opening_hours_structured', next);
                };
                return (
                  <div key={key} className="flex flex-wrap items-center gap-2">
                    <label className="flex w-44 items-center gap-2 text-sm font-semibold text-ink">
                      <input
                        type="checkbox"
                        checked={Boolean(entry)}
                        onChange={(e) => setDay(e.target.checked ? {} : null)}
                      />
                      {label}
                    </label>
                    <input
                      type="time"
                      className={`${fieldClass} w-32`}
                      disabled={!entry}
                      value={entry?.open || '11:00'}
                      onChange={(e) => setDay({ open: e.target.value })}
                    />
                    <span className="text-ink-muted">–</span>
                    <input
                      type="time"
                      className={`${fieldClass} w-32`}
                      disabled={!entry}
                      value={entry?.close || '22:00'}
                      onChange={(e) => setDay({ close: e.target.value })}
                    />
                    {!entry && <span className="text-xs text-ink-muted">Fermé</span>}
                  </div>
                );
              })}
            </div>
          </div>
          <label className="sm:col-span-2 block text-sm font-bold text-ink">
            Présentation
            <textarea rows={4} className={`${fieldClass} mt-1`} value={form.description} onChange={(e) => setField('description', e.target.value)} />
          </label>
          <label className="flex items-center gap-2 text-sm font-bold text-ink">
            <input type="checkbox" checked={form.takeaway} onChange={(e) => setField('takeaway', e.target.checked)} />
            À emporter
          </label>
          <label className="flex items-center gap-2 text-sm font-bold text-ink">
            <input type="checkbox" checked={form.delivery} onChange={(e) => setField('delivery', e.target.checked)} />
            Livraison
          </label>
          <label className="flex items-center gap-2 text-sm font-bold text-ink">
            <input type="checkbox" checked={form.reservations_open} onChange={(e) => setField('reservations_open', e.target.checked)} />
            Réservations de table ouvertes
          </label>
        </Panel>
        <button type="submit" disabled={saving} className={btnPrimary}>
          {saving ? 'Enregistrement…' : 'Enregistrer'}
        </button>
      </form>
    </RestaurantPage>
  );
}
