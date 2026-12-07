// ui/app/(authenticated)/organization/manage/billing/components/PlanCatalog.tsx

'use client';

import type { BillingPlan } from '@/shared/api';
import { formatPlanPrice, isPaidPlan, planQuotaLines, trialText, type UsageName } from '@/features/billing';

interface PlanCatalogProps {
  title: string;
  plans: BillingPlan[];
  actionLabel: string;
  busyLabel?: string;
  currentPlanId: string | null;
  trialDays: number | null;
  busyPlanId: string | null;
  onChoose: (plan: BillingPlan) => void;
  name?: UsageName;
}

export default function PlanCatalog({
  title,
  plans,
  actionLabel,
  busyLabel = 'Opening checkout...',
  currentPlanId,
  trialDays,
  busyPlanId,
  onChoose,
  name,
}: PlanCatalogProps) {
  if (plans.length === 0) return null;

  return (
    <section>
      <h2 className="text-lg font-semibold text-primary mb-3">{title}</h2>
      <div className="grid grid-cols-[repeat(auto-fit,minmax(min(16rem,100%),360px))] justify-center gap-4">
        {plans.map((plan) => {
          const isCurrent = plan.id === currentPlanId;
          return (
            <div key={plan.id} className={`card p-5 flex flex-col ${isCurrent ? 'border-info' : ''}`}>
              <div className="flex items-center justify-between gap-2 mb-1">
                <h3 className="font-semibold text-primary">{plan.name}</h3>
                {isCurrent && <span className="badge badge-info">Current plan</span>}
              </div>
              <p className="text-xl font-bold text-primary">{formatPlanPrice(plan)}</p>
              {trialDays !== null && isPaidPlan(plan) && plan.interval !== 'one_time' && (
                <p className="text-sm text-success">{trialText(trialDays)}</p>
              )}
              {plan.description && <p className="text-sm text-secondary mt-2">{plan.description}</p>}
              <ul className="text-sm text-secondary mt-3 space-y-1 flex-grow">
                {planQuotaLines(plan, name).map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
              <button
                type="button"
                className="btn-primary mt-4"
                disabled={isCurrent || busyPlanId !== null}
                onClick={() => onChoose(plan)}
              >
                {busyPlanId === plan.id ? busyLabel : isCurrent ? 'Current' : actionLabel}
              </button>
            </div>
          );
        })}
      </div>
    </section>
  );
}
