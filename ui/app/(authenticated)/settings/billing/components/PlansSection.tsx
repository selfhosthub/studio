// ui/app/(authenticated)/settings/billing/components/PlansSection.tsx

'use client';

import { useState } from 'react';
import Link from 'next/link';
import { Layers, PackagePlus } from 'lucide-react';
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
  useConfirm,
} from '@/shared/ui';
import { deleteBillingPlan, type BillingPlan, type QuotaName } from '@/shared/api';
import { useToast } from '@/features/toast';
import { refreshSetupChecklist } from '@/features/setup-checklist';
import { UNLIMITED, annualPricing, formatPlanPrice, formatQuotaValue } from '@/features/billing';
import { errorMessage, formatPrice, quotaField } from '../format';
import { PlanFormModal } from './PlanFormModal';

interface PlansSectionProps {
  plans: BillingPlan[];
  onChanged: () => Promise<void>;
}

const NEW_PLAN_KEY = 'new';

const LIMIT_COLUMNS: QuotaName[] = ['users', 'workflows', 'storage_mb', 'executions_per_month'];

const LINE_LABELS: Record<QuotaName, string> = {
  users: 'Users',
  workflows: 'Workflows',
  executions_per_month: 'Runs a month',
  storage_mb: 'Storage',
  providers: 'Providers',
};

type Editing = { plan: BillingPlan | null; copyOf?: BillingPlan } | null;

// One quota line: a number, Unlimited for a plan without a limit, or a dash for a pack that adds nothing.
function QuotaLine({ plan, quota }: { plan: BillingPlan; quota: QuotaName }) {
  const value = plan.quotas[quotaField(quota)];
  const none = value === null || (plan.kind === 'addon' && value === 0);
  return (
    <>
      <dt className="text-muted">{LINE_LABELS[quota]}</dt>
      <dd className={`text-right tabular-nums ${none ? 'text-muted' : ''}`}>
        {none ? (plan.kind === 'addon' ? '-' : UNLIMITED) : `${plan.kind === 'addon' ? '+' : ''}${formatQuotaValue(quota, value)}`}
      </dd>
    </>
  );
}

const LINES_CLASS = 'mx-auto w-52 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm';

export function PlansSection({ plans, onChanged }: PlansSectionProps) {
  const { toast } = useToast();
  const [editing, setEditing] = useState<Editing>(null);
  const confirm = useConfirm();

  const remove = async (plan: BillingPlan) => {
    const ok = await confirm({
      title: `Delete ${plan.name}?`,
      message: 'The plan is removed from Studio and archived in Stripe. This cannot be undone.',
      confirmLabel: 'Delete',
      variant: 'danger',
    });
    if (!ok) return;
    try {
      await deleteBillingPlan(plan.id);
      toast({ title: 'Plan deleted', variant: 'success' });
      await onChanged();
    } catch (err) {
      toast({ title: 'Plan not deleted', description: errorMessage(err), variant: 'destructive' });
    }
  };

  const saved = async () => {
    const created = editing?.plan === null;
    setEditing(null);
    toast({ title: created ? 'Plan created' : 'Plan saved', variant: 'success' });
    refreshSetupChecklist();
    await onChanged();
  };

  return (
    <div className="card space-y-4">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="section-title">Plans</h2>
          <p className="mt-1 text-sm text-muted">What you sell. A plan is a set of limits; a pack adds to them.</p>
        </div>
        <button
          type="button"
          className="btn-primary"
          title="Add a plan or an add-on pack. A priced one is created in Stripe when it is enabled."
          onClick={() => setEditing({ plan: null })}
        >
          Create
        </button>
      </div>

      {plans.length === 0 ? (
        <EmptyState title="No plans yet" description="Create a plan to start charging organizations." />
      ) : (
        <Table className="table-striped">
          <TableHeader>
            <tr>
              <TableHeaderCell>Plan</TableHeaderCell>
              <TableHeaderCell align="center">Limits</TableHeaderCell>
              <TableHeaderCell align="center">Price and reach</TableHeaderCell>
              <TableHeaderCell align="center">Status</TableHeaderCell>
            </tr>
          </TableHeader>
          <TableBody>
            {plans.map((plan) => {
              const annual = annualPricing(plan);
              const addon = plan.kind === 'addon';
              const KindIcon = addon ? PackagePlus : Layers;
              return (
                <TableRow key={plan.id}>
                  <TableCell className="align-top">
                    <div className="font-medium text-primary">{plan.name}</div>
                    <div className="text-xs text-muted">{plan.slug}</div>
                    <div className="mt-1 flex items-center gap-1.5 text-sm text-secondary">
                      <KindIcon className="h-4 w-4" aria-hidden="true" />
                      {addon ? 'Add-on pack' : 'Plan'}
                    </div>
                  </TableCell>
                  <TableCell className="align-top">
                    <dl className={LINES_CLASS}>
                      {LIMIT_COLUMNS.map((q) => (
                        <QuotaLine key={q} plan={plan} quota={q} />
                      ))}
                    </dl>
                  </TableCell>
                  <TableCell className="align-top">
                    <dl className={LINES_CLASS}>
                      <dt className="text-muted">Price</dt>
                      <dd className="text-right whitespace-nowrap">
                        {formatPlanPrice(plan)}
                        {annual && <div className="text-xs text-muted">{formatPrice(annual.annualCents, plan.currency)} / year</div>}
                      </dd>
                      <QuotaLine plan={plan} quota="providers" />
                      <dt className="text-muted">Subscribers</dt>
                      <dd className="text-right tabular-nums">{plan.subscribers ?? 0}</dd>
                    </dl>
                  </TableCell>
                  <TableCell className="align-top">
                    <div className="flex flex-wrap justify-center gap-1">
                      {plan.highlight && (
                        <StatusBadge status={plan.highlight} variant="info" title="The ribbon on this plan's pricing card." />
                      )}
                      {plan.is_default && (
                        <StatusBadge status="default" variant="info" title="New organizations start on this plan." />
                      )}
                      <StatusBadge
                        status={plan.is_active ? 'active' : 'inactive'}
                        variant={plan.is_active ? 'success' : 'default'}
                        className={plan.is_active ? '' : 'badge-off'}
                        title={
                          plan.is_active
                            ? 'Shown on the pricing page; organizations can choose it.'
                            : 'Hidden from the pricing page. Organizations already on it keep it.'
                        }
                      />
                      {plan.price_cents > 0 && (
                        <StatusBadge
                          status={plan.synced ? 'synced' : 'not synced'}
                          variant={plan.synced ? 'success' : 'warning'}
                          title={
                            plan.synced
                              ? 'Its product and price exist in Stripe, so it can be bought.'
                              : 'Stripe has no price for it yet. Configure Stripe and enable the plan to create one.'
                          }
                        />
                      )}
                    </div>
                    <div className="mt-3 flex justify-center gap-2">
                      <ActionButton
                        variant="change"
                        title="Change the name, description, price, limits or colors."
                        onClick={() => setEditing({ plan })}
                      >
                        Edit
                      </ActionButton>
                      <ActionButton
                        variant="secondary"
                        title="Start a new plan from this one. The copy starts inactive and does not share its Stripe price."
                        onClick={() => setEditing({ plan: null, copyOf: plan })}
                      >
                        Duplicate
                      </ActionButton>
                      {(plan.subscribers ?? 0) > 0 ? (
                        <Link
                          href={`/settings/billing?section=subscriptions&plan=${plan.id}`}
                          className="action-btn-warning"
                          title="Organizations are on this plan, so it cannot be deleted. See who, or set it inactive."
                        >
                          Subscribers
                        </Link>
                      ) : (
                        <ActionButton
                          variant="danger"
                          title="Remove it from Studio and archive it in Stripe. Only a plan nobody has ever been on can be deleted."
                          onClick={() => remove(plan)}
                        >
                          Delete
                        </ActionButton>
                      )}
                    </div>
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      )}

      {editing && (
        <PlanFormModal
          key={editing.plan ? editing.plan.id : editing.copyOf ? `copy-${editing.copyOf.id}` : NEW_PLAN_KEY}
          isOpen
          plan={editing.plan}
          copyOf={editing.copyOf}
          onClose={() => setEditing(null)}
          onSaved={saved}
        />
      )}
    </div>
  );
}
