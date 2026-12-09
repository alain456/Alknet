import React from 'react';

const SUCCESS_STATES = new Set([
  'ACCEPTED', 'ACCEPTEE', 'ACTIVE', 'APPROVED', 'COLLECTED', 'COMPLETED',
  'CONFIRMED', 'CONFIRMEE', 'PAID', 'PATIENT_ARRIVED', 'PRESENT', 'PUBLISHED',
  'READY', 'SUCCESS', 'VERIFIED', 'WAIVED',
]);

const WAITING_STATES = new Set([
  'AWAITING_PIN', 'CLARIFICATION_REQUESTED', 'COMPLEMENT_DEMANDE', 'EN_INSTRUCTION',
  'ENVOYEE', 'GRACE', 'IN_PROGRESS', 'LISTE_ATTENTE', 'NEW', 'PENDING',
  'PROCESSING', 'REFUNDED', 'REQUEST_SENT', 'RESCHEDULED', 'SUBMITTED', 'UNPAID',
  'WAITING', 'WAITING_ROOM',
]);

const ERROR_STATES = new Set([
  'CANCELLED', 'EXPIRED', 'FAILED', 'NO_SHOW', 'REFUSED', 'REJECTED', 'SUSPENDED',
]);

const TONE_CLASSES = {
  success: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/35 dark:text-emerald-200',
  waiting: 'bg-amber-100 text-amber-800 dark:bg-amber-900/35 dark:text-amber-200',
  error: 'bg-rose-100 text-rose-800 dark:bg-rose-900/35 dark:text-rose-200',
  neutral: 'bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-200',
};

function toneForStatus(status) {
  const normalized = String(status || '').toUpperCase();
  if (SUCCESS_STATES.has(normalized)) return 'success';
  if (WAITING_STATES.has(normalized)) return 'waiting';
  if (ERROR_STATES.has(normalized)) return 'error';
  return 'neutral';
}

export default function StatusBadge({ status, label, className = '' }) {
  const displayLabel = label || String(status || '—').replaceAll('_', ' ');
  return (
    <span className={`inline-flex items-center rounded-md px-2 py-1 text-[11px] font-semibold ${TONE_CLASSES[toneForStatus(status)]} ${className}`}>
      {displayLabel}
    </span>
  );
}