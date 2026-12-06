// ui/app/forgot-password/page.tsx

'use client';

import { useState } from 'react';
import Link from 'next/link';
import { requestPasswordReset } from '@/shared/api';
import { AuthCard } from '@/features/account-mail';
import { TurnstileWidget } from '@/features/turnstile';
import { useRegistrationSettings } from '@/entities/registration';

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState('');
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { turnstileSiteKey } = useRegistrationSettings();
  const [turnstileToken, setTurnstileToken] = useState<string | null>(null);
  const [turnstileReset, setTurnstileReset] = useState(0);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setError('Enter the email address of your account.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await requestPasswordReset(email.trim(), turnstileToken ?? undefined);
      setSent(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not send the email. Try again.');
      setTurnstileReset((n) => n + 1);
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthCard title="Reset your password">
      {sent ? (
        <div className="space-y-4">
          <p className="text-secondary">
            If {email.trim()} has an account, we sent it a link to choose a new password. The link works for one hour.
          </p>
          <p className="text-sm text-muted">No email? Check your spam folder, or try again in a minute.</p>
          <Link href="/login" className="link font-semibold">Back to sign in</Link>
        </div>
      ) : (
        <form onSubmit={submit} className="space-y-6">
          <p className="text-secondary">Enter your account&apos;s email address and we will send you a link to choose a new password.</p>
          {error && <div className="alert alert-error alert-error-text">{error}</div>}
          <div>
            <label htmlFor="email" className="form-label">Email</label>
            <input id="email" type="email" autoComplete="email" className="form-input" value={email} onChange={(e) => setEmail(e.target.value)} />
          </div>
          {turnstileSiteKey && (
            <TurnstileWidget siteKey={turnstileSiteKey} onToken={setTurnstileToken} resetKey={turnstileReset} />
          )}
          <button type="submit" className="w-full btn-primary" disabled={busy || Boolean(turnstileSiteKey && !turnstileToken)}>
            {busy ? 'Sending...' : 'Send the link'}
          </button>
          <p className="text-center text-sm">
            <Link href="/login" className="link">Back to sign in</Link>
          </p>
        </form>
      )}
    </AuthCard>
  );
}
