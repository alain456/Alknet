import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import api from '../api';

const KEY = 'isoko_hub_consent';
const VISITOR_KEY = 'isoko_hub_visitor_id';
const SYNCED_KEY = 'isoko_hub_consent_synced_v1';
const PENDING_EVENT_KEY = 'isoko_hub_consent_pending_event';
const POLICY_VERSION = '1';

function createId() {
  return window.crypto?.randomUUID?.()
    || 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (char) => {
      const random = Math.random() * 16 | 0;
      return (char === 'x' ? random : (random & 0x3 | 0x8)).toString(16);
    });
}

function getVisitorId() {
  try {
    let visitorId = localStorage.getItem(VISITOR_KEY);
    if (!visitorId) {
      visitorId = createId();
      localStorage.setItem(VISITOR_KEY, visitorId);
    }
    return visitorId;
  } catch {
    return createId();
  }
}

function recordChoice(choice, eventId = createId()) {
  return api.post('cms/public/consent/', {
    event_id: eventId,
    choice,
    visitor_id: getVisitorId(),
    policy_version: POLICY_VERSION,
  });
}

export default function ConsentBanner() {
  const [open, setOpen] = useState(() => {
    try {
      return !localStorage.getItem(KEY);
    } catch {
      return false;
    }
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  React.useEffect(() => {
    let choice;
    let eventId;
    try {
      choice = localStorage.getItem(KEY);
      if (!['essential', 'all'].includes(choice) || localStorage.getItem(SYNCED_KEY)) return;
      eventId = localStorage.getItem(PENDING_EVENT_KEY) || createId();
      localStorage.setItem(PENDING_EVENT_KEY, eventId);
    } catch {
      return;
    }

    recordChoice(choice, eventId)
      .then(() => {
        localStorage.setItem(SYNCED_KEY, '1');
        localStorage.removeItem(PENDING_EVENT_KEY);
      })
      .catch(() => {});
  }, []);

  if (!open) return null;

  const choose = async (value) => {
    setSaving(true);
    setError('');
    try {
      await recordChoice(value);
      localStorage.setItem(KEY, value);
      localStorage.setItem(SYNCED_KEY, '1');
    } catch {
      setError("Impossible d'enregistrer votre choix. Vérifiez votre connexion et réessayez.");
      setSaving(false);
      return;
    }
    setOpen(false);
    setSaving(false);
  };

  return (
    <div className="fixed bottom-4 left-4 right-4 z-70 max-w-3xl mx-auto bg-surface border border-border shadow-lg rounded-2xl p-4 flex flex-col sm:flex-row sm:items-center gap-3">
      <div className="flex-1">
        <p className="text-sm text-ink">
          Isoko Hub utilise les données de compte pour fournir le service.
          Consultez la{' '}
          <Link to="/pages/privacy" className="font-semibold text-primary underline">politique de confidentialité</Link>
          {' '}et les{' '}
          <Link to="/pages/terms" className="font-semibold text-primary underline">conditions</Link>.
        </p>
        {error ? <p role="alert" className="mt-2 text-xs font-medium text-red-700">{error}</p> : null}
      </div>
      <div className="flex gap-2 shrink-0">
        <button type="button" disabled={saving} onClick={() => choose('essential')} className="px-3 py-2 rounded-xl border border-primary text-primary text-sm font-semibold disabled:opacity-60">
          Essentiel
        </button>
        <button type="button" disabled={saving} onClick={() => choose('all')} className="px-3 py-2 rounded-xl bg-primary text-[#F5F5F5] text-sm font-semibold disabled:opacity-60">
          Accepter
        </button>
      </div>
    </div>
  );
}
