// ui/features/account-mail/NewPasswordForm.tsx

'use client';

import { useState } from 'react';

const MIN_LENGTH = 8;

interface NewPasswordFormProps {
  submitLabel: string;
  busyLabel: string;
  onSubmit: (password: string) => Promise<void>;
}

/** A new password typed twice, checked here before the link is spent. */
export function NewPasswordForm({ submitLabel, busyLabel, onSubmit }: NewPasswordFormProps) {
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (password.length < MIN_LENGTH) {
      setError(`Use at least ${MIN_LENGTH} characters.`);
      return;
    }
    if (password !== confirm) {
      setError('The passwords do not match.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await onSubmit(password);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong. Try again.');
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="space-y-6">
      {error && <div className="alert alert-error alert-error-text">{error}</div>}
      <div>
        <label htmlFor="new-password" className="form-label">New password</label>
        <input id="new-password" type="password" autoComplete="new-password" className="form-input" value={password} onChange={(e) => setPassword(e.target.value)} />
      </div>
      <div>
        <label htmlFor="confirm-password" className="form-label">Confirm password</label>
        <input id="confirm-password" type="password" autoComplete="new-password" className="form-input" value={confirm} onChange={(e) => setConfirm(e.target.value)} />
      </div>
      <button type="submit" className="w-full btn-primary" disabled={busy}>
        {busy ? busyLabel : submitLabel}
      </button>
    </form>
  );
}
