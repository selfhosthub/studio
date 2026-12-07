// ui/app/(authenticated)/settings/email/components/BotProtectionCard.tsx

'use client';

import { useState } from 'react';
import { updateEmailSettings, type EmailSettings } from '@/shared/api';
import { useToast } from '@/features/toast';
import { refreshSetupChecklist } from '@/features/setup-checklist';
import { errorMessage } from '@/features/billing/format';

interface BotProtectionCardProps {
  settings: EmailSettings;
  onSaved: (settings: EmailSettings) => void;
}

/** Cloudflare Turnstile keys; with both saved, sign-up, password reset and contact need a passed check. */
export function BotProtectionCard({ settings, onSaved }: BotProtectionCardProps) {
  const { toast } = useToast();
  const [siteKey, setSiteKey] = useState(settings.turnstile_site_key ?? '');
  const [secret, setSecret] = useState('');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const on = Boolean(settings.turnstile_site_key && settings.turnstile_secret_set);

  const save = async (clear = false) => {
    setSaving(true);
    setError(null);
    try {
      const saved = await updateEmailSettings(
        clear ? { turnstile_site_key: '', turnstile_secret: '' } : { turnstile_site_key: siteKey, ...(secret ? { turnstile_secret: secret } : {}) },
      );
      setSiteKey(saved.turnstile_site_key ?? '');
      setSecret('');
      onSaved(saved);
      refreshSetupChecklist();
      toast({ title: clear ? 'Bot protection turned off' : 'Bot protection saved', variant: 'success' });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div id="bot-protection" className="card scroll-mt-20 space-y-4">
      <div>
        <h2 className="section-title">Bot protection</h2>
        <p className="mt-1 text-sm text-muted">
          Cloudflare Turnstile checks that a person, not a script, fills in sign-up, password reset and the contact form. It works with email on or off. Create a widget for your site in the Cloudflare dashboard under Turnstile, then paste its two keys here.
        </p>
      </div>
      <div className={on ? 'alert-info' : 'alert-warning'}>
        <p className={on ? 'alert-info-text text-sm' : 'alert-warning-text text-sm'}>
          {on ? 'Bot protection is on.' : 'Bot protection is off. Those forms are limited by rate only.'}
        </p>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="turnstile-site-key" className="form-label">Site key</label>
          <input id="turnstile-site-key" className="form-input" autoComplete="off" value={siteKey} onChange={(e) => setSiteKey(e.target.value)} />
          <p className="form-helper">Public; shown to browsers with the check.</p>
        </div>
        <div>
          <label htmlFor="turnstile-secret" className="form-label">Secret key</label>
          <input
            id="turnstile-secret"
            type="password"
            className="form-input"
            autoComplete="new-password"
            placeholder={settings.turnstile_secret_set ? 'Saved. Type to replace it.' : ''}
            value={secret}
            onChange={(e) => setSecret(e.target.value)}
          />
          <p className="form-helper">Stored encrypted and never shown again.</p>
        </div>
      </div>
      {error && <p className="text-sm text-danger">{error}</p>}
      <div className="flex justify-end gap-3">
        {on && (
          <button type="button" className="btn-secondary" onClick={() => void save(true)} disabled={saving}>
            Turn off
          </button>
        )}
        <button type="button" className="btn-primary" onClick={() => void save()} disabled={saving}>
          {saving ? 'Saving...' : 'Save keys'}
        </button>
      </div>
    </div>
  );
}
