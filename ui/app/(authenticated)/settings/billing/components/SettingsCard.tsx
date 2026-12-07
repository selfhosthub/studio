// ui/app/(authenticated)/settings/billing/components/SettingsCard.tsx

'use client';

import { useState } from 'react';
import {
  updateBillingSettings,
  updateRegistrationSettings,
  type BillingSettings,
  type BillingSettingsUpdate,
  type RunRollover,
} from '@/shared/api';
import { useToast } from '@/features/toast';
import { refreshSetupChecklist } from '@/features/setup-checklist';
import { errorMessage } from '../format';

const STRIPE_ENV_NAMES = ['SHS_STRIPE_SECRET_KEY', 'SHS_STRIPE_WEBHOOK_SECRET', 'SHS_STRIPE_PUBLISHABLE_KEY'];

type ToggleKey = 'enabled' | 'free_plan_enabled' | 'trials_enabled';
type NumberKey = 'trial_days' | 'quota_grace_hours' | 'access_grace_days';

const NUMBER_FIELDS: { key: NumberKey; label: string; help: string }[] = [
  { key: 'trial_days', label: 'Trial days', help: 'How long a trial lasts.' },
  { key: 'quota_grace_hours', label: 'Quota grace hours', help: 'How long an organization may stay over its workflow quota. Storage blocks at its limit.' },
  { key: 'access_grace_days', label: 'Access grace days', help: 'How long an organization without a plan keeps full access before only billing is open.' },
];

interface SettingsCardProps {
  settings: BillingSettings;
  onSaved: (settings: BillingSettings) => void;
  allowRegistration: boolean;
  onRegistrationSaved: (allow: boolean) => void;
}

type OptionalNumberKey = 'run_rollover_cap' | 'run_pack_expiry_months';

type SettingsForm = Omit<Required<BillingSettingsUpdate>, NumberKey | OptionalNumberKey> &
  Record<NumberKey | OptionalNumberKey, string>;

// Picks the editable fields out of the settings response, numbers as the text the inputs hold.
const toForm = (s: BillingSettings): SettingsForm => ({
  enabled: s.enabled,
  free_plan_enabled: s.free_plan_enabled,
  trials_enabled: s.trials_enabled,
  trial_days: String(s.trial_days),
  quota_grace_hours: String(s.quota_grace_hours),
  access_grace_days: String(s.access_grace_days),
  pricing_banner_title: s.pricing_banner_title ?? '',
  pricing_banner_text: s.pricing_banner_text ?? '',
  usage_name: s.usage_name ?? '',
  usage_name_plural: s.usage_name_plural ?? '',
  run_rollover: s.run_rollover,
  run_rollover_cap: s.run_rollover_cap === null ? '' : String(s.run_rollover_cap),
  run_pack_expiry_months: s.run_pack_expiry_months === null ? '' : String(s.run_pack_expiry_months),
});

export function SettingsCard({ settings, onSaved, allowRegistration, onRegistrationSaved }: SettingsCardProps) {
  const { toast } = useToast();
  const [form, setForm] = useState(() => toForm(settings));
  const [signups, setSignups] = useState(allowRegistration);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const stripeReady = settings.stripe_configured;

  const setToggle = (key: ToggleKey, value: boolean) => setForm((f) => ({ ...f, [key]: value }));
  const setNumber = (key: NumberKey | OptionalNumberKey, value: string) => setForm((f) => ({ ...f, [key]: value }));
  const setText = (key: 'pricing_banner_title' | 'pricing_banner_text' | 'usage_name' | 'usage_name_plural', value: string) =>
    setForm((f) => ({ ...f, [key]: value }));

  const save = async () => {
    const blank = NUMBER_FIELDS.find((f) => !/^\d+$/.test(form[f.key].trim()));
    if (blank) {
      setError(`${blank.label} needs a whole number.`);
      return;
    }
    const optional: { key: OptionalNumberKey; label: string }[] = [
      { key: 'run_rollover_cap', label: 'Most carried over' },
      { key: 'run_pack_expiry_months', label: 'Packs expire after' },
    ];
    const bad = optional.find((f) => !/^\d*$/.test(form[f.key].trim()));
    if (bad) {
      setError(`${bad.label} needs a whole number or nothing.`);
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const saved = await updateBillingSettings({
        ...form,
        trial_days: Number(form.trial_days),
        quota_grace_hours: Number(form.quota_grace_hours),
        access_grace_days: Number(form.access_grace_days),
        run_rollover_cap: Number(form.run_rollover_cap.trim() || 0),
        run_pack_expiry_months: Number(form.run_pack_expiry_months.trim() || 0),
      });
      setForm(toForm(saved));
      onSaved(saved);
      if (signups !== allowRegistration) {
        await updateRegistrationSettings(signups);
        onRegistrationSaved(signups);
      }
      refreshSetupChecklist();
      toast({ title: 'Billing settings saved', variant: 'success' });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const toggles: { key: ToggleKey; label: string; disabled: boolean; help: string }[] = [
    {
      key: 'enabled',
      label: 'Billing enabled',
      disabled: !stripeReady && !form.enabled,
      help: stripeReady
        ? 'Organizations need a plan to keep using the platform.'
        : 'Configure Stripe on the server before turning billing on.',
    },
    { key: 'free_plan_enabled', label: 'Free plan enabled', disabled: false, help: 'New organizations start on the default free plan.' },
    { key: 'trials_enabled', label: 'Trials enabled', disabled: false, help: 'Paid plans start with a free trial.' },
  ];

  return (
    <div className="card space-y-6">
      <div>
        <h2 className="section-title">Settings</h2>
        <p className="mt-1 text-sm text-muted">Turn billing on and set trial and grace periods.</p>
      </div>

      <div className={stripeReady ? 'alert-info' : 'alert-warning'}>
        <p className={stripeReady ? 'alert-info-text text-sm' : 'alert-warning-text text-sm'}>
          {stripeReady ? 'Stripe is configured.' : 'Stripe is not configured. Set these in the server environment and restart:'}
        </p>
        {!stripeReady && (
          <ul className="mt-2 space-y-1 text-sm">
            {STRIPE_ENV_NAMES.map((name) => (
              <li key={name}>
                <code className="text-primary">{name}</code>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="space-y-4">
        <div id="allow-signups" className="flex scroll-mt-20 items-start gap-3">
          <input
            id="billing-allow-registration"
            type="checkbox"
            className="form-checkbox mt-1"
            checked={signups}
            aria-describedby="billing-allow-registration-help"
            onChange={(e) => setSignups(e.target.checked)}
          />
          <div>
            <label htmlFor="billing-allow-registration" className="block text-sm font-medium text-primary">Allow new sign-ups</label>
            <p id="billing-allow-registration-help" className="text-sm text-muted">
              When off, the Sign Up button and the registration page are hidden.
            </p>
          </div>
        </div>
        {toggles.map((t) => (
          <div key={t.key} className="flex items-start gap-3">
            <input
              id={`billing-${t.key}`}
              type="checkbox"
              className="form-checkbox mt-1"
              checked={form[t.key]}
              disabled={t.disabled}
              aria-describedby={`billing-${t.key}-help`}
              onChange={(e) => setToggle(t.key, e.target.checked)}
            />
            <div>
              <label htmlFor={`billing-${t.key}`} className="block text-sm font-medium text-primary">{t.label}</label>
              <p id={`billing-${t.key}-help`} className="text-sm text-muted">{t.help}</p>
            </div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        {NUMBER_FIELDS.map((f) => (
          <div key={f.key}>
            <label htmlFor={`billing-${f.key}`} className="form-label">
              {f.label}
            </label>
            <input
              id={`billing-${f.key}`}
              type="number"
              min={0}
              className="form-input"
              value={form[f.key]}
              onChange={(e) => setNumber(f.key, e.target.value)}
            />
            <p className="form-helper">{f.help}</p>
          </div>
        ))}
      </div>

      <div className="space-y-4">
        <div>
          <h3 className="text-sm font-semibold text-primary">Runs beyond the plan</h3>
          <p className="text-sm text-muted">
            What happens to a period&apos;s unused runs, and how long bought run packs last. Runs are used from the
            period&apos;s runs first, then carried-over runs, then packs, soonest expiring first.
          </p>
        </div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div>
            <label htmlFor="billing-run-rollover" className="form-label">Unused monthly runs</label>
            <select
              id="billing-run-rollover"
              className="form-select"
              value={form.run_rollover}
              onChange={(e) => setForm((f) => ({ ...f, run_rollover: e.target.value as RunRollover }))}
            >
              <option value="reset">Reset each period</option>
              <option value="rollover">Carry over to the next period</option>
            </select>
          </div>
          {form.run_rollover === 'rollover' && (
            <div>
              <label htmlFor="billing-run-rollover-cap" className="form-label">Most carried over</label>
              <input
                id="billing-run-rollover-cap"
                type="number"
                min={0}
                className="form-input"
                placeholder="No limit"
                value={form.run_rollover_cap}
                onChange={(e) => setNumber('run_rollover_cap', e.target.value)}
              />
              <p className="form-helper">The most runs an organization can carry. Empty for no limit.</p>
            </div>
          )}
          <div>
            <label htmlFor="billing-run-pack-expiry" className="form-label">Packs expire after (months)</label>
            <input
              id="billing-run-pack-expiry"
              type="number"
              min={0}
              className="form-input"
              placeholder="Never"
              value={form.run_pack_expiry_months}
              onChange={(e) => setNumber('run_pack_expiry_months', e.target.value)}
            />
            <p className="form-helper">Months a bought run pack lasts. Empty for never.</p>
          </div>
        </div>
      </div>

      <div className="space-y-4">
        <div>
          <h3 className="text-sm font-semibold text-primary">What a run is called</h3>
          <p className="text-sm text-muted">
            The word customers see for a run on the pricing page and their billing page. Leave empty for run and runs.
          </p>
        </div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="billing-usage-name" className="form-label">One</label>
            <input
              id="billing-usage-name"
              className="form-input"
              maxLength={40}
              placeholder="run"
              value={form.usage_name ?? ''}
              onChange={(e) => setText('usage_name', e.target.value)}
            />
          </div>
          <div>
            <label htmlFor="billing-usage-name-plural" className="form-label">Many</label>
            <input
              id="billing-usage-name-plural"
              className="form-input"
              maxLength={40}
              placeholder="runs"
              value={form.usage_name_plural ?? ''}
              onChange={(e) => setText('usage_name_plural', e.target.value)}
            />
          </div>
        </div>
      </div>

      <div className="space-y-4">
        <div>
          <h3 className="text-sm font-semibold text-primary">Pricing page banner</h3>
          <p className="text-sm text-muted">A highlight above the plans, such as a reason to subscribe now. Leave both empty to hide it.</p>
        </div>
        <div>
          <label htmlFor="billing-banner-title" className="form-label">Banner headline</label>
          <input
            id="billing-banner-title"
            className="form-input"
            maxLength={120}
            value={form.pricing_banner_title ?? ''}
            onChange={(e) => setText('pricing_banner_title', e.target.value)}
          />
        </div>
        <div>
          <label htmlFor="billing-banner-text" className="form-label">Banner text</label>
          <textarea
            id="billing-banner-text"
            className="form-input"
            rows={2}
            maxLength={500}
            value={form.pricing_banner_text ?? ''}
            onChange={(e) => setText('pricing_banner_text', e.target.value)}
          />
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
