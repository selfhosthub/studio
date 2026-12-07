// ui/app/(authenticated)/settings/billing/page.tsx

'use client';

import { Suspense } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { ErrorState, LoadingState } from '@/shared/ui';
import { useRoleAccess } from '@/features/roles';
import { useScrollToHash } from '@/shared/hooks/useScrollToHash';
import { useBillingAdmin } from './hooks/useBillingAdmin';
import { SettingsCard } from './components/SettingsCard';
import { PlansSection } from './components/PlansSection';
import { OpenSubscriptionsTable } from './components/OpenSubscriptionsTable';

const SECTIONS = [
  { id: 'settings', label: 'Settings' },
  { id: 'plans', label: 'Plans' },
  { id: 'subscriptions', label: 'Open subscriptions' },
] as const;

type SectionId = (typeof SECTIONS)[number]['id'];

const isSection = (value: string | null): value is SectionId => SECTIONS.some((s) => s.id === value);

function BillingSettingsContent() {
  const { hasAccess, isLoading: accessLoading } = useRoleAccess(['super_admin']);
  const billing = useBillingAdmin(Boolean(hasAccess));
  const router = useRouter();
  const params = useSearchParams();
  const requested = params.get('section');
  const section: SectionId = isSection(requested) ? requested : 'settings';
  useScrollToHash(Boolean(hasAccess && !billing.loading && billing.settings && !billing.error) && section === 'settings');

  if (accessLoading) return <LoadingState message="Loading billing..." />;
  if (!hasAccess) return null;
  if (billing.error) return <ErrorState message={billing.error} onRetry={billing.load} />;
  if (billing.loading || !billing.settings) return <LoadingState message="Loading billing..." />;

  return (
    <div className="space-y-6">
      <nav aria-label="Billing sections" className="flex gap-6 border-b border-primary">
        {SECTIONS.map((s) => (
          <button
            key={s.id}
            type="button"
            aria-current={section === s.id ? 'page' : undefined}
            className={`tab ${section === s.id ? 'tab-active' : 'tab-inactive'}`}
            onClick={() => router.replace(`/settings/billing?section=${s.id}`, { scroll: false })}
          >
            {s.label}
          </button>
        ))}
      </nav>

      {section === 'settings' && (
        <SettingsCard
          settings={billing.settings}
          onSaved={billing.setSettings}
          allowRegistration={billing.allowRegistration}
          onRegistrationSaved={billing.setAllowRegistration}
        />
      )}
      {section === 'plans' && <PlansSection plans={billing.plans} onChanged={billing.reloadPlans} />}
      {section === 'subscriptions' && <OpenSubscriptionsTable plans={billing.plans} initialPlanId={params.get('plan')} initialStatus={params.get('status')} />}
    </div>
  );
}

export default function BillingSettingsPage() {
  return (
    <Suspense fallback={<LoadingState message="Loading billing..." />}>
      <BillingSettingsContent />
    </Suspense>
  );
}
