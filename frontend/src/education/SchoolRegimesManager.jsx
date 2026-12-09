import React, { useCallback, useEffect, useState } from 'react';
import { Pencil, Plus, Save, Trash2, X } from 'lucide-react';
import educationService from './educationService';

const EMPTY_REGIME = {
  name: '',
  description: '',
  housing: '',
  meals: '',
  schedule: '',
  registration_fee_bif: '',
  monthly_fee_bif: '',
  housing_included: false,
  housing_fee_bif: '',
  meals_included: false,
  meals_fee_bif: '',
  conditions: '',
};

const fieldClass = 'w-full rounded-xl border border-border bg-white px-3 py-2 text-sm text-ink outline-none focus:border-primary';
const formatBif = (value) => `${Number(value).toLocaleString('fr-BI')} BIF`;

export default function SchoolRegimesManager() {
  const [regimes, setRegimes] = useState([]);
  const [form, setForm] = useState(EMPTY_REGIME);
  const [editingId, setEditingId] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await educationService.listSchoolRegimes();
      setRegimes(Array.isArray(data) ? data : (data?.results || []));
      setError('');
    } catch (e) {
      setError(e.message || 'Impossible de charger les régimes de l’école.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const setField = (key, value) => setForm((current) => ({ ...current, [key]: value }));

  const reset = () => {
    setForm({ ...EMPTY_REGIME });
    setEditingId('');
  };

  const save = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError('');
    setNotice('');
    try {
      const payload = {
        ...form,
        registration_fee_bif: form.registration_fee_bif === '' ? null : Number(form.registration_fee_bif),
        monthly_fee_bif: form.monthly_fee_bif === '' ? null : Number(form.monthly_fee_bif),
        housing_fee_bif: form.housing_included ? null : (
          form.housing_fee_bif === '' ? null : Number(form.housing_fee_bif)
        ),
        meals_fee_bif: form.meals_included ? null : (
          form.meals_fee_bif === '' ? null : Number(form.meals_fee_bif)
        ),
      };
      if (editingId) {
        await educationService.updateSchoolRegime(editingId, payload);
        setNotice('Régime mis à jour.');
      } else {
        await educationService.createSchoolRegime(payload);
        setNotice('Régime ajouté à la fiche de l’école.');
      }
      reset();
      await load();
    } catch (e) {
      setError(e.message || 'Enregistrement du régime impossible.');
    } finally {
      setSaving(false);
    }
  };

  const edit = (regime) => {
    setEditingId(regime.id);
    setForm({
      ...EMPTY_REGIME,
      name: regime.name || '',
      description: regime.description || '',
      housing: regime.housing || '',
      meals: regime.meals || '',
      schedule: regime.schedule || '',
      registration_fee_bif: regime.registration_fee_bif ?? '',
      monthly_fee_bif: regime.monthly_fee_bif ?? '',
      housing_included: regime.housing_included || false,
      housing_fee_bif: regime.housing_fee_bif ?? '',
      meals_included: regime.meals_included || false,
      meals_fee_bif: regime.meals_fee_bif ?? '',
      conditions: regime.conditions || '',
    });
    setNotice('');
    setError('');
  };

  const remove = async (regime) => {
    if (!window.confirm(`Supprimer le régime « ${regime.name} » ?`)) return;
    setError('');
    setNotice('');
    try {
      await educationService.deleteSchoolRegime(regime.id);
      if (editingId === regime.id) reset();
      setNotice('Régime supprimé.');
      await load();
    } catch (e) {
      setError(e.message || 'Suppression du régime impossible.');
    }
  };

  return (
    <section className="space-y-4 rounded-2xl border border-border bg-surface p-4 sm:p-5">
      <div>
        <h2 className="text-base font-extrabold text-ink">Régimes de l’école</h2>
        <p className="mt-1 text-sm text-ink-muted">
          Créez et gérez les régimes proposés par votre établissement. Les régimes enregistrés apparaissent sur la page publique.
        </p>
      </div>

      {error && <p role="alert" className="text-sm font-medium text-red-700">{error}</p>}
      {notice && <p role="status" className="text-sm font-semibold text-green-700">{notice}</p>}

      <form onSubmit={save} className="grid gap-3 md:grid-cols-2">
        <label className="text-sm font-semibold text-ink">
          Nom du régime *
          <input
            required
            maxLength={120}
            className={`${fieldClass} mt-1`}
            value={form.name}
            onChange={(event) => setField('name', event.target.value)}
            placeholder="Ex. Internat, Externat, Demi-pension"
          />
        </label>
        <label className="text-sm font-semibold text-ink">
          Horaires ou fréquence
          <input
            maxLength={255}
            className={`${fieldClass} mt-1`}
            value={form.schedule}
            onChange={(event) => setField('schedule', event.target.value)}
            placeholder="Ex. Retour à la maison chaque soir"
          />
        </label>
        {[
          ['description', 'Description', 'Décrivez le fonctionnement de ce régime.'],
          ['housing', 'Hébergement', 'Dortoir, logement sur place ou absence d’hébergement…'],
          ['meals', 'Repas', 'Repas inclus, cantine, horaires ou autres précisions…'],
          ['conditions', 'Conditions particulières', 'Ex. dossier médical, fournitures ou conditions d’admission…'],
        ].map(([key, label, placeholder]) => (
          <label key={key} className="text-sm font-semibold text-ink">
            {label}
            <textarea
              rows={3}
              className={`${fieldClass} mt-1`}
              value={form[key] ?? ''}
              onChange={(event) => setField(key, event.target.value)}
              placeholder={placeholder}
            />
          </label>
        ))}
        <fieldset className="grid gap-3 rounded-xl border border-border p-3 md:col-span-2 md:grid-cols-2">
          <legend className="px-1 text-sm font-bold text-ink">Tarifs (BIF)</legend>
          {[
            ['registration_fee_bif', 'Frais d’inscription'],
            ['monthly_fee_bif', 'Frais mensuels'],
          ].map(([key, label]) => (
            <label key={key} className="text-sm font-semibold text-ink">
              {label}
              <input
                type="number"
                min="0"
                step="1"
                className={`${fieldClass} mt-1`}
                value={form[key] ?? ''}
                onChange={(event) => setField(key, event.target.value)}
                placeholder="Laisser vide si non précisé"
              />
            </label>
          ))}
          {[
            ['housing', 'Hébergement inclus dans les frais mensuels', 'housing_included', 'housing_fee_bif', 'Coût séparé de l’hébergement (BIF)'],
            ['meals', 'Repas inclus dans les frais mensuels', 'meals_included', 'meals_fee_bif', 'Coût séparé des repas (BIF)'],
          ].map(([, label, includedKey, feeKey, feeLabel]) => (
            <div key={includedKey} className="space-y-2">
              <label className="flex items-center gap-2 text-sm font-medium text-ink">
                <input
                  type="checkbox"
                  checked={Boolean(form[includedKey])}
                  onChange={(event) => setForm((current) => ({
                    ...current,
                    [includedKey]: event.target.checked,
                    ...(event.target.checked ? { [feeKey]: '' } : {}),
                  }))}
                />
                {label}
              </label>
              <label className="block text-sm font-semibold text-ink">
                {feeLabel}
                <input
                  type="number"
                  min="0"
                  step="1"
                  disabled={form[includedKey]}
                  className={`${fieldClass} mt-1 disabled:bg-gray-100`}
                  value={form[feeKey] ?? ''}
                  onChange={(event) => setField(feeKey, event.target.value)}
                  placeholder="Laisser vide si non précisé"
                />
              </label>
            </div>
          ))}
        </fieldset>
        <div className="flex items-center gap-2 md:col-span-2">
          <button type="submit" disabled={saving} className="inline-flex items-center gap-2 rounded-xl bg-primary px-4 py-2.5 text-sm font-bold text-white disabled:opacity-50">
            <Save className="h-4 w-4" />
            {saving ? 'Enregistrement…' : editingId ? 'Enregistrer les modifications' : 'Ajouter le régime'}
          </button>
          {editingId ? (
            <button type="button" onClick={reset} className="inline-flex items-center gap-2 rounded-xl border border-border px-4 py-2.5 text-sm font-bold text-ink">
              <X className="h-4 w-4" /> Annuler
            </button>
          ) : (
            <span className="inline-flex items-center gap-2 text-xs text-ink-muted"><Plus className="h-4 w-4" /> Plusieurs régimes peuvent être ajoutés.</span>
          )}
        </div>
      </form>

      <div className="space-y-3">
        {loading ? (
          <p className="text-sm text-ink-muted">Chargement des régimes…</p>
        ) : regimes.length === 0 ? (
          <p className="rounded-xl border border-dashed border-border p-4 text-sm text-ink-muted">
            Aucun régime ajouté pour le moment.
          </p>
        ) : regimes.map((regime) => (
          <article key={regime.id} className="flex flex-col gap-3 rounded-xl border border-border bg-white p-4 sm:flex-row sm:items-start sm:justify-between">
            <div className="min-w-0">
              <h3 className="font-bold text-ink">{regime.name}</h3>
              {regime.description && <p className="mt-1 whitespace-pre-line text-sm text-ink-muted">{regime.description}</p>}
              <div className="mt-2 grid gap-2 text-xs text-ink-muted sm:grid-cols-2">
                {regime.registration_fee_bif != null && <p><strong className="text-ink">Inscription :</strong> {formatBif(regime.registration_fee_bif)}</p>}
                {regime.monthly_fee_bif != null && <p><strong className="text-ink">Par mois :</strong> {formatBif(regime.monthly_fee_bif)}</p>}
                {regime.housing_included && <p><strong className="text-ink">Hébergement :</strong> Inclus</p>}
                {regime.housing_fee_bif != null && <p><strong className="text-ink">Hébergement :</strong> {formatBif(regime.housing_fee_bif)}</p>}
                {regime.meals_included && <p><strong className="text-ink">Repas :</strong> Inclus</p>}
                {regime.meals_fee_bif != null && <p><strong className="text-ink">Repas :</strong> {formatBif(regime.meals_fee_bif)}</p>}
                {regime.housing && <p><strong className="text-ink">Hébergement :</strong> {regime.housing}</p>}
                {regime.meals && <p><strong className="text-ink">Repas :</strong> {regime.meals}</p>}
                {regime.schedule && <p><strong className="text-ink">Horaires/fréquence :</strong> {regime.schedule}</p>}
                {regime.conditions && <p><strong className="text-ink">Conditions :</strong> {regime.conditions}</p>}
              </div>
            </div>
            <div className="flex shrink-0 gap-2">
              <button type="button" onClick={() => edit(regime)} aria-label={`Modifier ${regime.name}`} className="inline-flex items-center gap-1 rounded-lg border border-border px-3 py-2 text-xs font-bold text-ink">
                <Pencil className="h-3.5 w-3.5" /> Modifier
              </button>
              <button type="button" onClick={() => remove(regime)} aria-label={`Supprimer ${regime.name}`} className="inline-flex items-center gap-1 rounded-lg border border-red-200 px-3 py-2 text-xs font-bold text-red-700">
                <Trash2 className="h-3.5 w-3.5" /> Supprimer
              </button>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}
