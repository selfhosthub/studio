// ui/app/(authenticated)/settings/email/page.tsx

'use client';

import { useCallback, useEffect, useState } from 'react';
import { ErrorState, LoadingState } from '@/shared/ui';
import { useRoleAccess } from '@/features/roles';
import { useScrollToHash } from '@/shared/hooks/useScrollToHash';
import { errorMessage } from '@/features/billing/format';
import { getEmailSettings, listOutboundEmails, type EmailSettings, type OutboundEmail } from '@/shared/api';
import { EmailSettingsCard } from './components/EmailSettingsCard';
import { TestEmailCard } from './components/TestEmailCard';
import { RecentEmailsTable } from './components/RecentEmailsTable';
import { BotProtectionCard } from './components/BotProtectionCard';

export default function EmailSettingsPage() {
  const { hasAccess, isLoading: accessLoading } = useRoleAccess(['super_admin']);
  const [settings, setSettings] = useState<EmailSettings | null>(null);
  const [emails, setEmails] = useState<OutboundEmail[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [failing, setFailing] = useState(false);

  // Loads the settings and the newest sends together.
  const load = useCallback(async () => {
    setError(null);
    try {
      const [nextSettings, nextEmails] = await Promise.all([getEmailSettings(), listOutboundEmails()]);
      setSettings(nextSettings);
      setEmails(nextEmails);
    } catch (err) {
      setError(errorMessage(err));
    }
  }, []);

  // Refreshes the sends list after a test send or a filter change.
  const reloadEmails = useCallback(async (onlyFailing = failing) => {
    setEmails(await listOutboundEmails(50, onlyFailing));
  }, [failing]);

  // Shows every message or only those retrying or given up on.
  const filter = (onlyFailing: boolean) => {
    setFailing(onlyFailing);
    void reloadEmails(onlyFailing);
  };

  useScrollToHash(Boolean(hasAccess && settings && !error));

  useEffect(() => {
    if (!hasAccess) return;
    void (async () => {
      await load();
    })();
  }, [hasAccess, load]);

  if (accessLoading) return <LoadingState message="Loading email..." />;
  if (!hasAccess) return null;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!settings) return <LoadingState message="Loading email..." />;

  return (
    <div className="space-y-6">
      <EmailSettingsCard settings={settings} onSaved={setSettings} />
      <TestEmailCard settings={settings} onSent={() => void reloadEmails()} />
      <RecentEmailsTable emails={emails} failing={failing} onFilter={filter} onRefresh={() => void reloadEmails()} />
      <BotProtectionCard settings={settings} onSaved={setSettings} />
    </div>
  );
}
