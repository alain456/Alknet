import React, { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import PasswordStrength from '../shared/components/PasswordStrength';
import PasswordInput from '../shared/components/PasswordInput';
import { FormFeedback, FormSubmitButton } from '../shared/components/FormState';
import { CheckCircle2 } from 'lucide-react';
import { api, ApiError } from '../shared/api';

export default function ResetPasswordPage() {
  const [searchParams] = useSearchParams();
  const uid = searchParams.get('uid') || '';
  const token = searchParams.get('token') || '';
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [isSuccess, setIsSuccess] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    if (!uid || !token) {
      setError('Lien de réinitialisation invalide. Demandez un nouveau lien.');
      return;
    }

    if (password !== confirmPassword) {
      setError('Les deux mots de passe ne correspondent pas.');
      return;
    }

    setIsLoading(true);
    try {
      await api.post('accounts/password-reset/confirm/', {
        uid,
        token,
        password,
      });
      setIsSuccess(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Impossible de réinitialiser le mot de passe.');
    } finally {
      setIsLoading(false);
    }
  };

  if (isSuccess) {
    return (
      <div className="w-full text-center text-ink">
        <div className="w-16 h-16 bg-primary text-surface rounded-full flex items-center justify-center mx-auto mb-6 border-2 border-accent">
          <CheckCircle2 className="w-8 h-8" />
        </div>
        <h2 className="text-3xl sm:text-4xl font-extrabold text-ink mb-2">Mot de passe mis à jour</h2>
        <p className="text-base text-ink-muted font-medium mb-8">
          Vous pouvez maintenant vous connecter avec ce nouveau mot de passe.
        </p>
        <Link
          to="/login"
          className="inline-block w-full bg-primary hover:opacity-95 text-surface font-bold text-base py-3 rounded-xl border-2 border-accent shadow-sm transition cursor-pointer"
        >
          Aller à la connexion
        </Link>
      </div>
    );
  }

  return (
    <div className="w-full text-ink">
      <div className="mb-8">
        <h2 className="text-3xl sm:text-4xl font-extrabold text-ink mb-2">Nouveau mot de passe</h2>
        <p className="text-base text-ink-muted font-medium">
          Choisissez un mot de passe différent de l’ancien.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-5">
        <FormFeedback pending={isLoading} error={error} />

        <div>
          <label className="block text-sm sm:text-base font-bold text-ink mb-1.5">
            Nouveau mot de passe
          <PasswordInput
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="new-password"
            className="px-4 py-3 border-2 border-accent rounded-xl focus:border-alert bg-surface text-ink text-base font-medium transition"
            placeholder="Au moins 6 caractères"
          />
          <PasswordStrength password={password} />
          </label>
        </div>

        <div>
          <label className="block text-sm sm:text-base font-bold text-ink mb-1.5">
            Confirmer le mot de passe
          <PasswordInput
            required
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
            autoComplete="new-password"
            className="px-4 py-3 border-2 border-accent rounded-xl focus:border-alert bg-surface text-ink text-base font-medium transition"
            placeholder="Le même mot de passe"
          />
          </label>
        </div>

        <FormSubmitButton
          busy={isLoading}
          busyLabel="Enregistrement…"
          className="w-full bg-primary hover:opacity-95 text-surface font-bold text-base py-3 rounded-xl border-2 border-accent shadow-sm transition flex justify-center items-center gap-2 mt-4 disabled:opacity-70 disabled:cursor-not-allowed cursor-pointer"
        >
          Enregistrer le mot de passe
        </FormSubmitButton>
      </form>
    </div>
  );
}
