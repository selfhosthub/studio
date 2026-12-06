// ui/app/(authenticated)/settings/email/components/TestEmailCard.tsx

'use client';

import { useState } from 'react';
import { sendTestEmail, type EmailSettings } from '@/shared/api';
import { refreshSetupChecklist } from '@/features/setup-checklist';
import { useToast } from '@/features/toast';
import { useUser } from '@/entities/user';
import { errorMessage } from '@/features/billing/format';

interface TestEmailCardProps {
  settings: EmailSettings;
  onSent: () => void;
}

export function TestEmailCard({ settings, onSent }: TestEmailCardProps) {
  const { toast } = useToast();
  const { user } = useUser();
  const [to, setTo] = useState(user?.email ?? '');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const ready = Boolean(settings.smtp_host && settings.from_address);

  const send = async () => {
    setSending(true);
    setError(null);
    try {
      await sendTestEmail(to.trim());
      refreshSetupChecklist();
      toast({ title: `Test email sent to ${to.trim()}`, variant: 'success' });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSending(false);
      onSent();
    }
  };

  return (
    <div className="card space-y-4">
      <div>
        <h2 className="section-title">Send a test email</h2>
        <p className="mt-1 text-sm text-muted">Sends one message now with the saved settings, even while email is off.</p>
      </div>
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
        <div className="flex-1">
          <label htmlFor="email-test-to" className="form-label">Send to</label>
          <input id="email-test-to" type="email" className="form-input" value={to} onChange={(e) => setTo(e.target.value)} />
        </div>
        <button type="button" className="btn-primary" onClick={send} disabled={!ready || sending || !to.trim()}>
          {sending ? 'Sending...' : 'Send test email'}
        </button>
      </div>
      {!ready && <p className="form-helper">Save an SMTP host and a From address first.</p>}
      {error && <p className="text-sm text-danger">{error}</p>}
    </div>
  );
}
