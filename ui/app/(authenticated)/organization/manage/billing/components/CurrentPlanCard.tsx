// ui/app/(authenticated)/organization/manage/billing/components/CurrentPlanCard.tsx

'use client';

import { useState } from 'react';
import { CreditCard, RefreshCw } from 'lucide-react';
import type { AccountOverview } from '@/shared/api';
import { Modal, StatusBadge } from '@/shared/ui';
import { formatDay, formatMoment, formatPlanPrice } from '@/features/billing';

interface CurrentPlanCardProps {
  overview: AccountOverview;
  busy: boolean;
  activating?: boolean;
  onManage: () => void;
  onRefresh: () => Promise<void>;
  onCancel: (subscriptionId: string) => Promise<void>;
}

const ENDED_STATUSES = ['canceled', 'ended', 'expired'];

export default function CurrentPlanCard({ overview, busy, activating = false, onManage, onRefresh, onCancel }: CurrentPlanCardProps) {
  const [confirming, setConfirming] = useState(false);
  const { plan, subscription } = overview;

  const fromStripe = subscription !== null && subscription.source === 'stripe';
  const canCancel =
    fromStripe &&
    !subscription.cancel_at_period_end &&
    !ENDED_STATUSES.includes(subscription.status);

  const confirmCancel = async () => {
    setConfirming(false);
    await onCancel(subscription!.id);
  };

  return (
    <div className="card p-6">
      <div className="flex items-center gap-3 mb-4">
        <CreditCard className="w-5 h-5 text-info" />
        <h2 className="text-lg font-semibold text-primary">Current plan</h2>
      </div>

      {plan && subscription ? (
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-3">
            <span className="text-xl font-bold text-primary">{plan.name}</span>
            <span className="text-secondary">{formatPlanPrice(plan)}</span>
            <StatusBadge status={subscription.status} />
          </div>
          {subscription.trial_end && (
            <p className="text-sm text-secondary">Trial ends {formatDay(subscription.trial_end)}</p>
          )}
          {subscription.current_period_end && (
            <p className="text-sm text-secondary">Current period ends {formatDay(subscription.current_period_end)}</p>
          )}
          {subscription.cancel_at_period_end && (
            <p className="text-sm text-warning">
              This subscription cancels at the end of the period
              {subscription.current_period_end ? ` on ${formatDay(subscription.current_period_end)}` : ''}.
            </p>
          )}
          {fromStripe && (
            <p className="flex flex-wrap items-center gap-2 text-sm text-muted">
              <span>{subscription.synced_at ? `Synced with Stripe ${formatMoment(subscription.synced_at)}` : 'Not yet synced with Stripe'}</span>
              <button type="button" className="btn-secondary btn-sm inline-flex items-center gap-1" onClick={() => void onRefresh()} disabled={busy}>
                <RefreshCw className="w-3.5 h-3.5" />
                Refresh
              </button>
            </p>
          )}
        </div>
      ) : activating ? (
        <p className="text-secondary inline-flex items-center gap-2" role="status">
          <RefreshCw className="w-4 h-4 animate-spin" />
          Payment received. Activating your plan...
        </p>
      ) : (
        <p className="text-secondary">No plan yet. Choose one below.</p>
      )}

      {(overview.portal_available || canCancel) && (
        <div className="flex flex-wrap gap-3 mt-6">
          {overview.portal_available && (
            <button type="button" className="btn-secondary" onClick={onManage} disabled={busy}>
              Manage payment and invoices
            </button>
          )}
          {canCancel && (
            <button type="button" className="btn-danger" onClick={() => setConfirming(true)} disabled={busy}>
              Cancel subscription
            </button>
          )}
        </div>
      )}

      <Modal isOpen={confirming} onClose={() => setConfirming(false)} title="Cancel subscription" size="sm">
        <div className="p-6">
          <p className="text-secondary mb-6">
            Your plan stays active until the end of the current period, then it ends. You can choose a plan again at any time.
          </p>
          <div className="flex justify-end gap-3">
            <button type="button" className="btn-secondary" onClick={() => setConfirming(false)}>
              Keep subscription
            </button>
            <button type="button" className="btn-danger" onClick={confirmCancel}>
              Cancel at period end
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
