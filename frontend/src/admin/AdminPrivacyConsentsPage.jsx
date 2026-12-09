import React, { useCallback, useEffect, useState } from 'react';
import { RefreshCw, ShieldCheck } from 'lucide-react';
import api from '../shared/api';

function formatDate(value) {
  return new Intl.DateTimeFormat('fr-FR', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(value));
}

export default function AdminPrivacyConsentsPage() {
  const [records, setRecords] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadRecords = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await api.get('cms/admin/consents/', { auth: true, noCache: true });
      setRecords(data.results || []);
      setTotal(data.total || 0);
    } catch (err) {
      setError(err.message || 'Impossible de charger le registre de consentement.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadRecords();
  }, [loadRecords]);

  return (
    <div className="p-4 sm:p-6 lg:p-8">
      <div className="flex items-start justify-between gap-4 mb-6">
        <div>
          <div className="flex items-center gap-2 text-primary">
            <ShieldCheck className="w-5 h-5" />
            <p className="text-xs font-bold uppercase">Confidentialité</p>
          </div>
          <h1 className="mt-2 text-2xl font-extrabold text-ink">Choix de consentement</h1>
          <p className="mt-1 text-sm text-ink-muted">
            {total} choix enregistrés. Les {Math.min(total, 500)} plus récents sont affichés.
          </p>
        </div>
        <button
          type="button"
          onClick={loadRecords}
          disabled={loading}
          aria-label="Actualiser le registre"
          title="Actualiser"
          className="w-10 h-10 shrink-0 inline-flex items-center justify-center rounded-lg border border-border bg-white text-ink hover:border-primary disabled:opacity-50"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
        </button>
      </div>

      {error ? <p role="alert" className="mb-4 rounded-lg bg-red-50 p-3 text-sm text-red-800">{error}</p> : null}

      <div className="overflow-x-auto rounded-lg border border-border bg-white">
        <table className="w-full min-w-170 text-left text-sm">
          <thead className="bg-surface text-xs uppercase text-ink-muted">
            <tr>
              <th className="px-4 py-3 font-semibold">Date</th>
              <th className="px-4 py-3 font-semibold">Client</th>
              <th className="px-4 py-3 font-semibold">Choix</th>
              <th className="px-4 py-3 font-semibold">Version</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {loading && records.length === 0 ? (
              <tr><td colSpan="4" className="px-4 py-8 text-center text-ink-muted">Chargement…</td></tr>
            ) : records.length === 0 ? (
              <tr><td colSpan="4" className="px-4 py-8 text-center text-ink-muted">Aucun choix enregistré.</td></tr>
            ) : records.map((record) => (
              <tr key={record.id}>
                <td className="whitespace-nowrap px-4 py-3 text-ink-muted">{formatDate(record.created_at)}</td>
                <td className="px-4 py-3">
                  {record.user_email ? (
                    <>
                      <p className="font-semibold text-ink">{record.user_name || record.user_email}</p>
                      {record.user_name ? <p className="text-xs text-ink-muted">{record.user_email}</p> : null}
                    </>
                  ) : (
                    <>
                      <p className="font-semibold text-ink">Visiteur non connecté</p>
                      <p className="text-xs text-ink-muted">ID navigateur : {record.visitor_id}</p>
                    </>
                  )}
                </td>
                <td className="px-4 py-3">
                  <span className={`inline-flex rounded-md px-2 py-1 text-xs font-bold ${record.choice === 'all' ? 'bg-green-50 text-green-800' : 'bg-gray-100 text-gray-700'}`}>
                    {record.choice === 'all' ? 'Accepter' : 'Essentiel'}
                  </span>
                </td>
                <td className="px-4 py-3 text-ink-muted">{record.policy_version}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}