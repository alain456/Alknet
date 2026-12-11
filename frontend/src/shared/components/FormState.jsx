import React from 'react';

export function FormFeedback({ pending = false, error = '', success = '', className = '' }) {
  const isError = !pending && Boolean(error);
  const message = pending ? 'Envoi en cours…' : error || success;

  if (!message) return null;

  return (
    <div
      role={isError ? 'alert' : 'status'}
      aria-live={isError ? 'assertive' : 'polite'}
      className={`rounded-lg px-3 py-2 text-sm ${
        isError
          ? 'bg-red-50 text-red-800'
          : pending
            ? 'bg-gray-50 text-gray-700'
            : 'bg-emerald-50 text-emerald-800'
      } ${className}`}
    >
      {message}
    </div>
  );
}

export function FormSubmitButton({
  type = 'submit',
  busy = false,
  disabled = false,
  busyLabel = 'Enregistrement…',
  className = '',
  onClick,
  children,
}) {
  return (
    <button
      type={type}
      disabled={disabled || busy}
      aria-busy={busy}
      onClick={onClick}
      className={className}
    >
      {busy ? busyLabel : children}
    </button>
  );
}