// ui/app/(authenticated)/organizations/[id]/billing/components/SubscriptionsSection.tsx

'use client';

import { useState } from 'react';
import {
  ActionButton,
  EmptyState,
  StatusBadge,
  Table,
  TableBody,
  TableCell,
  TableHeader,
  TableHeaderCell,
  TableRow,
} from '@/shared/ui';
import {
  assignManualSubscription,
  endSubscription,
  grantFreePeriod,
  syncOrganizationSubscriptions,
  type BillingPlan,
  type Subscription,
} from '@/shared/api';
import { useToast } from '@/features/toast';
import { dayToIso, formatDay } from '@/app/(authenticated)/settings/billing/format';
import { formatMoment } from '@/features/billing';
import { ReasonModal } from './ReasonModal';

const MANUAL_SOURCE = 'manual';

type Dialog = { kind: 'assign' } | { kind: 'grant' } | { kind: 'end'; subscription: Subscription } | null;

interface SubscriptionsSectionProps {
  orgId: string;
  plans: BillingPlan[];
  subscriptions: Subscription[];
  onChanged: () => Promise<void>;
}

export function SubscriptionsSection({ orgId, plans, subscriptions, onChanged }: SubscriptionsSectionProps) {
  const { toast } = useToast();
  const [dialog, setDialog] = useState<Dialog>(null);
  const [planId, setPlanId] = useState('');
  const [start, setStart] = useState('');
  const [until, setUntil] = useState('');
  const planNames = new Map(plans.map((p) => [p.id, p.name]));
  const manual = subscriptions.filter((s) => s.source === MANUAL_SOURCE);
  const fromStripe = subscriptions.filter((s) => s.source === 'stripe');
  const lastSynced = fromStripe.map((s) => s.synced_at).filter((v): v is string => v !== null).sort().pop() ?? null;

  // Clears the form fields and opens a dialog.
  const open = (next: Dialog) => {
    setPlanId('');
    setStart('');
    setUntil('');
    setDialog(next);
  };

  // Closes the open dialog, toasts and refreshes the subscriptions.
  const finish = async (title: string) => {
    setDialog(null);
    toast({ title, variant: 'success' });
    await onChanged();
  };

  const submitAssign = async (reason: string) => {
    await assignManualSubscription(orgId, {
      plan_id: planId,
      reason,
      ...(start ? { started_at: dayToIso(start) } : {}),
      ...(until ? { until: dayToIso(until) } : {}),
    });
    await finish('Plan assigned');
  };

  const submitGrant = async (reason: string) => {
    await grantFreePeriod(orgId, { plan_id: planId, until: dayToIso(until), reason });
    await finish('Free period granted');
  };

  const refreshFromStripe = async () => {
    await syncOrganizationSubscriptions(orgId);
    await finish('Refreshed from Stripe');
  };

  const submitEnd = async (subscription: Subscription, reason: string) => {
    await endSubscription(subscription.id, reason);
    await finish('Subscription ended');
  };

  const planSelect = (
    <div>
      <label htmlFor="billing-plan" className="form-label">Plan</label>
      <select id="billing-plan" className="form-select" value={planId} onChange={(e) => setPlanId(e.target.value)}>
        <option value="">Choose a plan</option>
        {plans.filter((p) => p.is_active).map((p) => (
          <option key={p.id} value={p.id}>
            {p.kind === 'addon' ? `${p.name} (add-on pack)` : p.name}
          </option>
        ))}
      </select>
    </div>
  );

  const dateInput = (id: string, label: string, value: string, onChange: (v: string) => void, help?: string) => (
    <div>
      <label htmlFor={id} className="form-label">{label}</label>
      <input id={id} type="date" className="form-input" value={value} onChange={(e) => onChange(e.target.value)} />
      {help && <p className="form-helper">{help}</p>}
    </div>
  );

  return (
    <div className="card space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 className="section-title">Subscriptions</h2>
          <p className="mt-1 text-sm text-muted">Manual subscriptions for clients invoiced off platform, and free periods.</p>
        </div>
        <div className="flex gap-2">
          <button type="button" className="btn-primary" onClick={() => open({ kind: 'assign' })}>Assign plan</button>
          <button type="button" className="btn-secondary" onClick={() => open({ kind: 'grant' })}>Grant free period</button>
        </div>
      </div>

      {fromStripe.length > 0 && (
        <p className="flex flex-wrap items-center gap-2 text-sm text-muted">
          <span>{lastSynced ? `Synced with Stripe ${formatMoment(lastSynced)}` : 'Not yet synced with Stripe'}</span>
          <button type="button" className="btn-secondary btn-sm" onClick={() => void refreshFromStripe()}>Refresh from Stripe</button>
        </p>
      )}

      {manual.length === 0 ? (
        <EmptyState title="No manual subscriptions" />
      ) : (
        <Table>
          <TableHeader>
            <tr>
              <TableHeaderCell>Plan</TableHeaderCell>
              <TableHeaderCell>Status</TableHeaderCell>
              <TableHeaderCell>Started</TableHeaderCell>
              <TableHeaderCell>Period end</TableHeaderCell>
              <TableHeaderCell>Actions</TableHeaderCell>
            </tr>
          </TableHeader>
          <TableBody>
            {manual.map((s) => (
              <TableRow key={s.id}>
                <TableCell>{planNames.has(s.plan_id) ? planNames.get(s.plan_id) : s.plan_id}</TableCell>
                <TableCell><StatusBadge status={s.status} /></TableCell>
                <TableCell>{formatDay(s.started_at)}</TableCell>
                <TableCell>{formatDay(s.current_period_end)}</TableCell>
                <TableCell>
                  <ActionButton variant="danger" onClick={() => open({ kind: 'end', subscription: s })}>End</ActionButton>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}

      {dialog?.kind === 'assign' && (
        <ReasonModal
          title="Assign plan"
          confirmLabel="Assign"
          validate={() => (planId ? null : 'Choose a plan.')}
          onSubmit={submitAssign}
          onClose={() => setDialog(null)}
        >
          {planSelect}
          {dateInput('billing-start', 'Start date', start, setStart, 'Leave empty to start now.')}
          {dateInput('billing-end', 'End date', until, setUntil, 'Leave empty to run until ended.')}
        </ReasonModal>
      )}

      {dialog?.kind === 'grant' && (
        <ReasonModal
          title="Grant free period"
          confirmLabel="Grant"
          validate={() => (!planId ? 'Choose a plan.' : until ? null : 'Choose an end date.')}
          onSubmit={submitGrant}
          onClose={() => setDialog(null)}
        >
          {planSelect}
          {dateInput('billing-until', 'Until', until, setUntil)}
        </ReasonModal>
      )}

      {dialog?.kind === 'end' && (
        <ReasonModal
          title="End subscription"
          confirmLabel="End subscription"
          description="The organization loses this plan now."
          danger
          onSubmit={(reason) => submitEnd(dialog.subscription, reason)}
          onClose={() => setDialog(null)}
        />
      )}
    </div>
  );
}
