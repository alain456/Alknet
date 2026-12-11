import React, { useState } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import SocialLogins from '../shared/components/SocialLogins';
import PasswordInput from '../shared/components/PasswordInput';
import { FormFeedback, FormSubmitButton } from '../shared/components/FormState';
import api from '../shared/api';
import { useAuth } from '../context/AuthContext';

export default function LoginPage() {
  const [challenge, setChallenge] = useState('');
  const [otp, setOtp] = useState('');
  const [info, setInfo] = useState('');
  const [error, setError] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const { login, getRedirectPath, establishSession } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const returnTo = location.state?.from;
  const infoMessage = location.state?.message;
  const form = useForm({ defaultValues: { email: '', password: '' } });

  const onLogin = form.handleSubmit(async (values, event) => {
    setError('');
    setIsLoading(true);
    try {
      const formEl = event?.nativeEvent?.target || event?.target;
      const fd = formEl instanceof HTMLFormElement ? new FormData(formEl) : null;
      const email = String(fd?.get('email') || values.email || '').trim();
      const password = String(fd?.get('password') || values.password || '');
      const result = await login(email, password);
      setIsLoading(false);
      if (result?.two_factor_required) {
        setChallenge(result.challenge);
        setInfo('Un code à 6 chiffres a été envoyé à votre e-mail.');
        return;
      }
      if (returnTo && typeof returnTo === 'string' && returnTo.startsWith('/')) {
        navigate(returnTo);
        return;
      }
      navigate(getRedirectPath(result));
    } catch (err) {
      setIsLoading(false);
      setError(err.message || 'Connexion impossible. Vérifiez l’e-mail et le mot de passe.');
    }
  });

  return (
    <div className="w-full text-ink">
      <div className="mb-8">
        <h2 className="text-3xl sm:text-4xl font-extrabold text-ink mb-2">Bon retour</h2>
        <p className="text-base text-ink-muted font-medium">Indiquez vos identifiants pour vous connecter.</p>
      </div>

      {infoMessage && (
        <div className="mb-6 p-4 bg-primary/10 border-2 border-accent rounded-xl text-sm sm:text-base text-ink font-medium">
          {infoMessage}
        </div>
      )}

      {info && <FormFeedback success={info} className="mb-6" />}

      {challenge ? (
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            setError('');
            setIsLoading(true);
            try {
              const data = await api.post('accounts/login/verify/', { challenge, code: otp });
              const loggedUser = await establishSession(data.user);
              if (returnTo && typeof returnTo === 'string' && returnTo.startsWith('/')) navigate(returnTo);
              else navigate(getRedirectPath(loggedUser));
            } catch (err) {
              setError(err.message || 'Code refusé');
            } finally {
              setIsLoading(false);
            }
          }}
          className="space-y-5"
        >
          <label className="block text-sm font-bold text-ink mb-1.5">
            Code e-mail
            <input
            value={otp}
            onChange={(e) => setOtp(e.target.value)}
            inputMode="numeric"
            autoComplete="one-time-code"
            className="w-full px-4 py-3 border-2 border-accent rounded-xl bg-surface text-ink outline-none"
            placeholder="6 chiffres"
          />
          </label>
          <FormFeedback pending={isLoading} error={error} />
          <FormSubmitButton busy={isLoading} busyLabel="Vérification…" className="w-full bg-primary text-surface font-bold py-3 rounded-xl disabled:opacity-60">
            Confirmer
          </FormSubmitButton>
        </form>
      ) : (
      <form onSubmit={onLogin} className="space-y-5">
        <FormFeedback pending={isLoading} error={error} />
        <div>
          <label className="block text-sm sm:text-base font-bold text-ink mb-1.5">
            E-mail
            <input
              type="email"
              autoComplete="username"
              className="mt-1.5 w-full px-4 py-3 border-2 border-accent rounded-xl focus:border-alert bg-surface text-ink text-base font-medium outline-none transition"
              placeholder="vous@exemple.com"
              {...form.register('email', { required: true })}
            />
          </label>
        </div>

        <div>
          <label className="block text-sm sm:text-base font-bold text-ink mb-1.5">
            Mot de passe
          <PasswordInput
            autoComplete="current-password"
            className="px-4 py-3 border-2 border-accent rounded-xl focus:border-alert bg-surface text-ink text-base font-medium transition"
            {...form.register('password', { required: true })}
          />
          </label>
        </div>

        <div className="flex items-center justify-between gap-3 flex-wrap">
          <label className="flex items-center cursor-pointer">
            <input type="checkbox" className="w-4 h-4 rounded border-2 border-accent text-primary focus:ring-accent" />
            <span className="ml-2 text-sm sm:text-base text-ink font-medium">Rester connecté</span>
          </label>
          <Link to="/forgot-password" className="text-sm sm:text-base font-bold text-accent hover:text-alert">
            Mot de passe oublié ?
          </Link>
        </div>

        <FormSubmitButton
          busy={isLoading}
          busyLabel="Connexion…"
          className="w-full bg-primary hover:opacity-95 text-surface font-bold text-base py-3 rounded-xl border-2 border-accent shadow-sm transition flex justify-center items-center gap-2 disabled:opacity-70 disabled:cursor-not-allowed cursor-pointer"
        >
          Se connecter
        </FormSubmitButton>
      </form>
      )}

      <SocialLogins nextPath={typeof returnTo === 'string' ? returnTo : undefined} />

      <p className="mt-8 text-center text-sm sm:text-base text-ink font-medium">
        Pas encore de compte ?{' '}
        <Link to="/register" className="font-extrabold text-primary hover:text-accent">
          Créer un compte
        </Link>
      </p>
    </div>
  );
}
