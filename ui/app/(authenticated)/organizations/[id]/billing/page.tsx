// ui/app/(authenticated)/organizations/[id]/billing/page.tsx

'use client';

import { useParams } from 'next/navigation';
import { ErrorState, LoadingState } from '@/shared/ui';
import { useRoleAccess } from '@/features/roles';
import { useOrgBilling } from './hooks/useOrgBilling';
import { UsageSection } from './components/UsageSection';
import { SubscriptionsSection } from './components/SubscriptionsSection';
import { TransactionsTable } from './components/TransactionsTable';
import { OverrideHistoryTable } from './components/OverrideHistoryTable';

export default function OrganizationBillingPage() {
  const params = useParams();
  const orgId = params.id as string;
  const { hasAccess, isLoading: accessLoading } = useRoleAccess(['super_admin']);
  const billing = useOrgBilling(orgId, Boolean(hasAccess));

  if (accessLoading) return <LoadingState message="Loading billing..." />;
  if (!hasAccess) return null;
  if (billing.error) return <ErrorState message={billing.error} onRetry={billing.load} />;
  if (billing.loading) return <LoadingState message="Loading billing..." />;

  return (
    <div className="space-y-6">
      <UsageSection orgId={orgId} usage={billing.usage} onChanged={billing.refreshQuotas} />
      <SubscriptionsSection
        orgId={orgId}
        plans={billing.plans}
        subscriptions={billing.subscriptions}
        onChanged={billing.refreshSubscriptions}
      />
      <TransactionsTable transactions={billing.transactions} />
      <OverrideHistoryTable history={billing.history} />
    </div>
  );
}
