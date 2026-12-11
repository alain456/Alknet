import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import SocialLogins from '../shared/components/SocialLogins';
import PasswordStrength from '../shared/components/PasswordStrength';
import PasswordInput from '../shared/components/PasswordInput';
import { FormFeedback, FormSubmitButton } from '../shared/components/FormState';
import { useAuth } from '../context/AuthContext';

export default function RegisterPage() {
  const form = useForm({
    defaultValues: { firstName: '', lastName: '', email: '', password: '' },
  });
  const [error, setError] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const { register: registerAccount } = useAuth();
  const navigate = useNavigate();
  const password = form.watch('password');

  const onSubmit = form.handleSubmit(async (values) => {
    setError('');
    setIsLoading(true);
    try {
      const newUser = await registerAccount({ ...values, role: 'CUSTOMER' });
      setIsLoading(false);
      navigate(newUser?.role === 'SUPER_ADMIN' ? '/admin' : '/dashboard');
    } catch (err) {
      setIsLoading(false);
      setError(err.message || 'Inscription impossible. Vérifiez les informations.');
    }
  });

  const fieldClass =
    'w-full px-4 py-3 border-2 border-accent rounded-xl focus:border-alert bg-surface text-ink text-base font-medium outline-none transition';

  return (
    <div className="w-full text-ink">
      <div className="mb-6">
        <h2 className="text-3xl sm:text-4xl font-extrabold text-ink mb-2">Créer un compte</h2>
        <p className="text-base text-ink-muted font-medium">Rejoignez Isoko Hub pour réserver, commander et vous inscrire.</p>
      </div>

      <FormFeedback pending={isLoading} error={error} className="mb-6" />

      <form onSubmit={onSubmit} className="space-y-5">
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm sm:text-base font-bold text-ink mb-1.5">
              Prénom
              <input type="text" className={`${fieldClass} mt-1.5`} placeholder="Prénom" {...form.register('firstName', { required: true })} />
            </label>
          </div>
          <div>
            <label className="block text-sm sm:text-base font-bold text-ink mb-1.5">
              Nom
              <input type="text" className={`${fieldClass} mt-1.5`} placeholder="Nom" {...form.register('lastName', { required: true })} />
            </label>
          </div>
        </div>

        <div>
          <label className="block text-sm sm:text-base font-bold text-ink mb-1.5">
            E-mail
            <input type="email" className={`${fieldClass} mt-1.5`} placeholder="vous@exemple.com" {...form.register('email', { required: true })} />
          </label>
        </div>

        <div>
          <label className="block text-sm sm:text-base font-bold text-ink mb-1.5">
            Mot de passe
          <PasswordInput
            autoComplete="new-password"
            className="px-4 py-3 border-2 border-accent rounded-xl focus:border-alert bg-surface text-ink text-base font-medium transition"
            placeholder="Au moins 6 caractères"
            {...form.register('password', { required: true, minLength: 6 })}
          />
          </label>
          <PasswordStrength password={password} />
        </div>

        <FormSubmitButton
          busy={isLoading}
          busyLabel="Création du compte…"
          className="w-full bg-primary hover:opacity-95 text-surface font-bold text-base py-3 rounded-xl border-2 border-accent shadow-sm transition flex justify-center items-center gap-2 mt-2 disabled:opacity-70 disabled:cursor-not-allowed cursor-pointer"
        >
          Créer le compte
        </FormSubmitButton>
      </form>

      <SocialLogins nextPath="/dashboard" />

      <p className="mt-6 text-center text-sm sm:text-base text-ink font-medium">
        Déjà un compte ?{' '}
        <Link to="/login" className="font-extrabold text-primary hover:text-accent">
          Se connecter
        </Link>
      </p>
    </div>
  );
}
