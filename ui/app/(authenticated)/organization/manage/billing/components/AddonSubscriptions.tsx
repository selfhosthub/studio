// ui/app/(authenticated)/organization/manage/billing/components/AddonSubscriptions.tsx

'use client';

import type { BillingPlan, Subscription } from '@/shared/api';
import { StatusBadge } from '@/shared/ui';
import { formatDay } from '@/features/billing';

export default function AddonSubscriptions({ addons, plans }: { addons: Subscription[]; plans: BillingPlan[] }) {
  if (addons.length === 0) return null;

  const nameOf = (planId: string) => {
    const plan = plans.find((candidate) => candidate.id === planId);
    return plan ? plan.name : 'Add-on pack';
  };

  return (
    <section>
      <h2 className="text-lg font-semibold text-primary mb-3">Your add-on packs</h2>
      <ul className="card divide-y divide-primary">
        {addons.map((addon) => (
          <li key={addon.id} className="flex flex-wrap items-center justify-between gap-2 p-4">
            <span className="font-medium text-primary">{nameOf(addon.plan_id)}</span>
            <span className="flex items-center gap-3 text-sm text-secondary">
              {addon.current_period_end && <span>Renews {formatDay(addon.current_period_end)}</span>}
              <StatusBadge status={addon.status} />
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
