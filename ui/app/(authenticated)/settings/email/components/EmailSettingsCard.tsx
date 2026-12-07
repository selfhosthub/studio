// ui/app/(authenticated)/settings/email/components/EmailSettingsCard.tsx

'use client';

import { useState } from 'react';
import { updateEmailSettings, type EmailSettings, type EmailSettingsUpdate, type SmtpSecurity } from '@/shared/api';
import { useToast } from '@/features/toast';
import { refreshSetupChecklist } from '@/features/setup-checklist';
import { errorMessage } from '@/features/billing/format';

const SECURITY_OPTIONS: { value: SmtpSecurity; label: string }[] = [
  { value: 'starttls', label: 'STARTTLS (port 587)' },
  { value: 'tls', label: 'TLS (port 465)' },
  { value: 'none', label: 'None (local relays only)' },
];

const WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

type TextKey = 'smtp_host' | 'smtp_username' | 'from_name' | 'from_address' | 'reply_to';

interface Form {
  enabled: boolean;
  contact_to_super_admins: boolean;
  digest_weekday: number;
  digest_hour: number;
  smtp_host: string;
  smtp_port: string;
  smtp_security: SmtpSecurity;
  smtp_username: string;
  smtp_password: string;
  from_name: string;
  from_address: string;
  reply_to: string;
}

// The editable fields as the inputs hold them; the password always starts empty.
const toForm = (s: EmailSettings): Form => ({
  enabled: s.enabled,
  contact_to_super_admins: s.contact_to_super_admins,
  digest_weekday: s.digest_weekday,
  digest_hour: s.digest_hour,
  smtp_host: s.smtp_host ?? '',
  smtp_port: String(s.smtp_port),
  smtp_security: s.smtp_security,
  smtp_username: s.smtp_username ?? '',
  smtp_password: '',
  from_name: s.from_name ?? '',
  from_address: s.from_address ?? '',
  reply_to: s.reply_to ?? '',
});

const TEXT_FIELDS: { key: TextKey; label: string; help: string; type?: string }[] = [
  { key: 'smtp_host', label: 'SMTP host', help: 'Your mail provider\'s SMTP server, such as smtp.postmarkapp.com.' },
  { key: 'smtp_username', label: 'Username', help: 'Leave empty if the server takes mail without signing in.' },
  { key: 'from_name', label: 'From name', help: 'The sender name people see, such as your company name.' },
  { key: 'from_address', label: 'From address', help: 'An address on a domain your provider has verified.', type: 'email' },
  { key: 'reply_to', label: 'Reply-to address', help: 'Where replies go. Leave empty to use the From address.', type: 'email' },
];

interface EmailSettingsCardProps {
  settings: EmailSettings;
  onSaved: (settings: EmailSettings) => void;
}

export function EmailSettingsCard({ settings, onSaved }: EmailSettingsCardProps) {
  const { toast } = useToast();
  const [form, setForm] = useState(() => toForm(settings));
  const [clearPassword, setClearPassword] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const set = <K extends keyof Form>(key: K, value: Form[K]) => setForm((f) => ({ ...f, [key]: value }));

  const save = async () => {
    const port = Number(form.smtp_port);
    if (!/^\d+$/.test(form.smtp_port.trim()) || port < 1 || port > 65535) {
      setError('Port needs a whole number from 1 to 65535.');
      return;
    }
    setSaving(true);
    setError(null);
    const update: EmailSettingsUpdate = {
      enabled: form.enabled,
      smtp_host: form.smtp_host,
      smtp_port: port,
      smtp_security: form.smtp_security,
      smtp_username: form.smtp_username,
      from_name: form.from_name,
      reply_to: form.reply_to,
      digest_weekday: form.digest_weekday,
      digest_hour: form.digest_hour,
      contact_to_super_admins: form.contact_to_super_admins,
    };
    if (form.from_address.trim()) update.from_address = form.from_address.trim();
    if (clearPassword) update.smtp_password = '';
    else if (form.smtp_password) update.smtp_password = form.smtp_password;
    try {
      const saved = await updateEmailSettings(update);
      setForm(toForm(saved));
      setClearPassword(false);
      onSaved(saved);
      refreshSetupChecklist();
      toast({ title: 'Email settings saved', variant: 'success' });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="card space-y-6">
      <div>
        <h2 className="section-title">Email</h2>
        <p className="mt-1 text-sm text-muted">
          Studio sends account and notification email through your SMTP provider. With email off, Studio runs as usual and sends nothing.
        </p>
      </div>

      <div className={settings.configured ? 'alert-info' : 'alert-warning'}>
        <p className={settings.configured ? 'alert-info-text text-sm' : 'alert-warning-text text-sm'}>
          {settings.configured ? 'Email is on.' : 'Email is off. Studio sends no email until it is turned on here.'}
        </p>
      </div>

      <div className="flex items-start gap-3">
        <input
          id="email-enabled"
          type="checkbox"
          className="form-checkbox mt-1"
          checked={form.enabled}
          onChange={(e) => set('enabled', e.target.checked)}
        />
        <div>
          <label htmlFor="email-enabled" className="block text-sm font-medium text-primary">Email enabled</label>
          <p className="form-helper">Needs an SMTP host and a From address.</p>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        {TEXT_FIELDS.slice(0, 1).map((f) => (
          <div key={f.key}>
            <label htmlFor={`email-${f.key}`} className="form-label">{f.label}</label>
            <input id={`email-${f.key}`} className="form-input" value={form[f.key]} onChange={(e) => set(f.key, e.target.value)} />
            <p className="form-helper">{f.help}</p>
          </div>
        ))}
        <div>
          <label htmlFor="email-smtp_port" className="form-label">Port</label>
          <input id="email-smtp_port" className="form-input" inputMode="numeric" value={form.smtp_port} onChange={(e) => set('smtp_port', e.target.value)} />
        </div>
        <div>
          <label htmlFor="email-smtp_security" className="form-label">Security</label>
          <select
            id="email-smtp_security"
            className="form-select"
            value={form.smtp_security}
            onChange={(e) => set('smtp_security', e.target.value as SmtpSecurity)}
          >
            {SECURITY_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>{o.label}</option>
            ))}
          </select>
        </div>
        {TEXT_FIELDS.slice(1, 2).map((f) => (
          <div key={f.key}>
            <label htmlFor={`email-${f.key}`} className="form-label">{f.label}</label>
            <input id={`email-${f.key}`} className="form-input" autoComplete="off" value={form[f.key]} onChange={(e) => set(f.key, e.target.value)} />
            <p className="form-helper">{f.help}</p>
          </div>
        ))}
        <div>
          <label htmlFor="email-smtp_password" className="form-label">Password</label>
          <input
            id="email-smtp_password"
            type="password"
            className="form-input"
            autoComplete="new-password"
            disabled={clearPassword}
            placeholder={settings.password_set ? 'Saved. Type to replace it.' : ''}
            value={form.smtp_password}
            onChange={(e) => set('smtp_password', e.target.value)}
          />
          <p className="form-helper">Stored encrypted and never shown again. For Postmark, the server API token.</p>
          {settings.password_set && (
            <label className="mt-2 flex items-center gap-2 text-sm text-secondary">
              <input type="checkbox" className="form-checkbox" checked={clearPassword} onChange={(e) => setClearPassword(e.target.checked)} />
              Remove the saved password
            </label>
          )}
        </div>
        {TEXT_FIELDS.slice(2).map((f) => (
          <div key={f.key}>
            <label htmlFor={`email-${f.key}`} className="form-label">{f.label}</label>
            <input id={`email-${f.key}`} type={f.type ?? 'text'} className="form-input" value={form[f.key]} onChange={(e) => set(f.key, e.target.value)} />
            <p className="form-helper">{f.help}</p>
          </div>
        ))}
      </div>

      <div className="flex items-start gap-3">
        <input
          id="email-contact"
          type="checkbox"
          className="form-checkbox mt-1"
          checked={form.contact_to_super_admins}
          onChange={(e) => set('contact_to_super_admins', e.target.checked)}
        />
        <div>
          <label htmlFor="email-contact" className="block text-sm font-medium text-primary">Also email contact form messages to super admins</label>
          <p className="form-helper">Every message from the public contact form is kept in Studio under Messages. This adds a copy by email to every super admin, and replying answers the sender.</p>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="email-digest_weekday" className="form-label">Weekly summary day</label>
          <select
            id="email-digest_weekday"
            className="form-select"
            value={form.digest_weekday}
            onChange={(e) => set('digest_weekday', Number(e.target.value))}
          >
            {WEEKDAYS.map((day, i) => (
              <option key={day} value={i}>{day}</option>
            ))}
          </select>
          <p className="form-helper">Users who choose a weekly summary get it on this day.</p>
        </div>
        <div>
          <label htmlFor="email-digest_hour" className="form-label">Weekly summary hour (UTC)</label>
          <select
            id="email-digest_hour"
            className="form-select"
            value={form.digest_hour}
            onChange={(e) => set('digest_hour', Number(e.target.value))}
          >
            {Array.from({ length: 24 }, (_, h) => (
              <option key={h} value={h}>{`${String(h).padStart(2, '0')}:00`}</option>
            ))}
          </select>
        </div>
      </div>

      {error && <p className="text-sm text-danger">{error}</p>}

      <div className="flex justify-end">
        <button type="button" className="btn-primary" onClick={save} disabled={saving}>
          {saving ? 'Saving...' : 'Save'}
        </button>
      </div>
    </div>
  );
}
