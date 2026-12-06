// ui/app/(authenticated)/settings/notifications/page.tsx

'use client';

import { useCallback, useEffect, useState } from 'react';
import { ErrorState, LoadingState } from '@/shared/ui';
import { useToast } from '@/features/toast';
import { useUser } from '@/entities/user';
import { errorMessage } from '@/features/billing/format';
import {
  getEmailPreferences,
  updateEmailPreferences,
  type EmailKind,
  type EmailMode,
  type EmailPreferences,
} from '@/shared/api';

// Kinds in the order shown, with who receives them
const KINDS: { kind: EmailKind; label: string; help: string; adminOnly?: boolean }[] = [
  { kind: 'run_failed', label: 'Run failed', help: 'A run stopped with an error.', adminOnly: true },
  { kind: 'run_needs_action', label: 'Run needs you', help: 'A run waits for an approval or a manual trigger.', adminOnly: true },
  { kind: 'run_completed', label: 'Run completed', help: 'A run finished successfully.', adminOnly: true },
  { kind: 'run_activity', label: 'Other run activity', help: 'A run started, was cancelled, or waits on a provider.', adminOnly: true },
  { kind: 'workflow_message', label: 'Workflow messages', help: 'A workflow step sent you a notification.' },
  { kind: 'billing', label: 'Billing', help: 'Plan, payment and limit changes for your organization.', adminOnly: true },
  { kind: 'other', label: 'Everything else', help: 'Any other notification in the bell.' },
];

const MODES: { value: EmailMode; label: string }[] = [
  { value: 'off', label: 'Off' },
  { value: 'immediate', label: 'Right away' },
  { value: 'weekly', label: 'Weekly summary' },
];

export default function NotificationSettingsPage() {
  const { user } = useUser();
  const { toast } = useToast();
  const [prefs, setPrefs] = useState<EmailPreferences | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const isAdmin = user?.role === 'admin' || user?.role === 'super_admin';

  const load = useCallback(async () => {
    setError(null);
    try {
      setPrefs(await getEmailPreferences());
    } catch (err) {
      setError(errorMessage(err));
    }
  }, []);

  useEffect(() => {
    void (async () => {
      await load();
    })();
  }, [load]);

  // Saves one change at once, so there is no Save button to forget.
  const save = async (update: Parameters<typeof updateEmailPreferences>[0]) => {
    setSaving(true);
    try {
      setPrefs(await updateEmailPreferences(update));
      toast({ title: 'Email preferences saved', variant: 'success' });
    } catch (err) {
      toast({ title: errorMessage(err), variant: 'destructive' });
    } finally {
      setSaving(false);
    }
  };

  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!prefs) return <LoadingState message="Loading email preferences..." />;

  const modeOf = (kind: EmailKind) => prefs.kinds.find((k) => k.kind === kind)?.mode ?? 'off';
  const shown = KINDS.filter((k) => isAdmin || !k.adminOnly);

  return (
    <div className="card space-y-6">
      <div>
        <h2 className="section-title">Email notifications</h2>
        <p className="mt-1 text-sm text-muted">
          Choose which notifications also reach you by email. Everything still shows in the bell. Account email, such as password resets, always arrives.
        </p>
      </div>

      {!prefs.email_enabled && (
        <div className="alert-info">
          <p className="alert-info-text text-sm">This platform does not send email right now. Your choices apply once it does.</p>
        </div>
      )}

      <div className="flex items-start gap-3">
        <input
          id="email-unsubscribed"
          type="checkbox"
          className="form-checkbox mt-1"
          checked={prefs.unsubscribed}
          disabled={saving}
          onChange={(e) => void save({ unsubscribed: e.target.checked })}
        />
        <div>
          <label htmlFor="email-unsubscribed" className="block text-sm font-medium text-primary">Stop all notification email</label>
          <p className="form-helper">Overrides every choice below.</p>
        </div>
      </div>

      <div className="divide-y divide-primary">
        {shown.map((k) => (
          <div key={k.kind} className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <label htmlFor={`email-mode-${k.kind}`} className="block text-sm font-medium text-primary">{k.label}</label>
              <p className="form-helper">{k.help}</p>
            </div>
            <select
              id={`email-mode-${k.kind}`}
              className="form-select sm:w-48"
              value={modeOf(k.kind)}
              disabled={saving || prefs.unsubscribed}
              onChange={(e) => void save({ kinds: [{ kind: k.kind, mode: e.target.value as EmailMode }] })}
            >
              {MODES.map((m) => (
                <option key={m.value} value={m.value}>{m.label}</option>
              ))}
            </select>
          </div>
        ))}
      </div>
    </div>
  );
}
