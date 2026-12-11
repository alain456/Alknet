import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import providerService, { REQUEST_STATUS_LABELS } from './providerService';
import RequestThread from './RequestThread';
import { formatRequestWhen } from './requestUtils';
import { FormFeedback, FormSubmitButton } from '../shared/components/FormState';

const fieldClass = 'w-full border border-border rounded-lg px-3 py-2 bg-white';

const emptyDetails = {
  client_name: '',
  client_email: '',
  client_phone: '',
  client_address: '',
  message: '',
};

export default function ServiceRequestFollow({ authMode = false }) {
  const { token, id } = useParams();
  const [dossier, setDossier] = useState(null);
  const [error, setError] = useState('');
  const [body, setBody] = useState('');
  const [busy, setBusy] = useState(false);
  const [success, setSuccess] = useState('');
  const [details, setDetails] = useState(emptyDetails);

  const load = () => {
    const loader = authMode
      ? providerService.getMyRequest(id)
      : providerService.getPublicRequest(token);
    return loader
      .then((data) => {
        setDossier(data);
        setDetails({
          client_name: data.client_name || '',
          client_email: data.client_email || '',
          client_phone: data.client_phone || '',
          client_address: data.client_address || '',
          message: data.message || '',
        });
      })
      .catch((err) => setError(err.message || 'Demande introuvable'));
  };

  useEffect(() => { load(); }, [token, id, authMode]);

  const send = async (event) => {
    event.preventDefault();
    if (!body.trim()) return;
    setBusy(true);
    setError('');
    setSuccess('');
    try {
      const data = authMode
        ? await providerService.replyMyRequest(id, body.trim())
        : await providerService.replyPublicRequest(token, body.trim());
      setDossier(data);
      setBody('');
      setSuccess('Message envoyé.');
    } catch (err) {
      setError(err.message || 'Envoi impossible');
    } finally {
      setBusy(false);
    }
  };

  const saveDetails = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError('');
    setSuccess('');
    try {
      const data = authMode
        ? await providerService.updateMyRequestDetails(id, details)
        : await providerService.updatePublicRequestDetails(token, details);
      setDossier(data);
      setDetails({
        client_name: data.client_name || '',
        client_email: data.client_email || '',
        client_phone: data.client_phone || '',
        client_address: data.client_address || '',
        message: data.message || '',
      });
      setSuccess('Demande mise à jour et renvoyée.');
    } catch (err) {
      setError(err.message || 'Mise à jour impossible');
    } finally {
      setBusy(false);
    }
  };

  if (!dossier && !error) return <p className="text-ink-muted">Chargement…</p>;

  const canEdit = Boolean(dossier?.can_edit_details);

  return (
    <div className={authMode ? 'space-y-4 max-w-3xl' : 'min-h-screen bg-surface'}>
      <div className={authMode ? '' : 'max-w-3xl mx-auto px-4 py-8 space-y-4'}>
        {!authMode && (
          <p className="text-sm">
            <Link to="/services" className="text-primary font-semibold">Prestataires</Link>
          </p>
        )}
        {authMode && (
          <p className="text-sm">
            <Link to="/dashboard/demandes" className="text-primary font-semibold">← Mes demandes</Link>
          </p>
        )}
        <FormFeedback pending={busy} error={error} success={success} />
        {dossier && (
          <section className="bg-white rounded-2xl p-5 space-y-4">
            <div className="flex flex-wrap justify-between gap-2">
              <div>
                <p className="text-xs font-semibold text-ink-muted">{dossier.reference}</p>
                <h1 className="text-2xl font-bold text-ink">{dossier.provider_name || 'Demande'}</h1>
                <p className="text-sm text-ink-muted">
                  {dossier.service_title || 'Demande générale'}
                  {dossier.created_at ? ` · ${formatRequestWhen(dossier.created_at)}` : ''}
                </p>
              </div>
              <span className="text-xs font-semibold">{REQUEST_STATUS_LABELS[dossier.status] || dossier.status}</span>
            </div>
            {canEdit && (
              <p className="text-sm text-ink">
                Le prestataire a refusé ce dossier ou demande des informations supplémentaires.
                Mettez à jour vos coordonnées et votre besoin, puis renvoyez.
              </p>
            )}
            <RequestThread messages={dossier.messages} />
            {canEdit ? (
              <form onSubmit={saveDetails} className="space-y-3">
                <label className="block text-sm space-y-1">
                  <span className="font-medium text-ink">Nom et prénom *</span>
                  <input
                    required
                    value={details.client_name}
                    onChange={(e) => setDetails({ ...details, client_name: e.target.value })}
                    className={fieldClass}
                  />
                </label>
                <label className="block text-sm space-y-1">
                  <span className="font-medium text-ink">E-mail *</span>
                  <input
                    required
                    type="email"
                    value={details.client_email}
                    onChange={(e) => setDetails({ ...details, client_email: e.target.value })}
                    className={fieldClass}
                  />
                </label>
                <label className="block text-sm space-y-1">
                  <span className="font-medium text-ink">Téléphone *</span>
                  <input
                    required
                    value={details.client_phone}
                    onChange={(e) => setDetails({ ...details, client_phone: e.target.value })}
                    className={fieldClass}
                  />
                </label>
                <label className="block text-sm space-y-1">
                  <span className="font-medium text-ink">Adresse *</span>
                  <input
                    required
                    value={details.client_address}
                    onChange={(e) => setDetails({ ...details, client_address: e.target.value })}
                    className={fieldClass}
                  />
                </label>
                <label className="block text-sm space-y-1">
                  <span className="font-medium text-ink">Votre besoin *</span>
                  <textarea
                    required
                    rows={4}
                    value={details.message}
                    onChange={(e) => setDetails({ ...details, message: e.target.value })}
                    className={fieldClass}
                  />
                </label>
                <FormSubmitButton busy={busy} busyLabel="Envoi…" className="px-4 py-2 bg-primary text-white rounded-xl font-semibold disabled:opacity-40">
                  Mettre à jour et renvoyer
                </FormSubmitButton>
              </form>
            ) : (
              <form onSubmit={send} className="space-y-2">
                <label className="block text-sm space-y-1">
                  <span className="font-medium text-ink">Votre message</span>
                  <textarea
                    required
                    rows={4}
                    value={body}
                    onChange={(e) => setBody(e.target.value)}
                    className="w-full border border-border rounded-lg px-3 py-2 bg-white"
                  />
                </label>
                <FormSubmitButton busy={busy} busyLabel="Envoi…" className="px-4 py-2 bg-primary text-white rounded-xl font-semibold disabled:opacity-40">
                  Envoyer
                </FormSubmitButton>
              </form>
            )}
          </section>
        )}
      </div>
    </div>
  );
}
