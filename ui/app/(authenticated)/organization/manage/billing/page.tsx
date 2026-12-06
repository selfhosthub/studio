// ui/app/(authenticated)/organization/manage/billing/page.tsx

'use client';

import { Suspense, useCallback, useEffect, useRef, useState } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import {
  cancelAccountSubscription,
  listAccountPlans,
  listAccountTransactions,
  openBillingPortal,
  syncBillingAccount,
  startCheckout,
  type BillingPlan,
  type BillingTransaction,
} from '@/shared/api';
import { ErrorState, LoadingState } from '@/shared/ui';
import { useToast } from '@/features/toast';
import { BILLING_PATH, errorMessage, useBillingAccount, usageName } from '@/features/billing';

const ACTIVATING_INTERVAL_MS = 3000;
const ACTIVATING_TRIES = 20;
import { useUser } from '@/entities/user';
import Link from 'next/link';
import AccessCallout from './components/AccessCallout';
import CurrentPlanCard from './components/CurrentPlanCard';
import UsageTable from './components/UsageTable';
import PlanCatalog from './components/PlanCatalog';
import AddonSubscriptions from './components/AddonSubscriptions';
import TransactionsTable from './components/TransactionsTable';

function BillingContent() {
  const { overview, error, reload } = useBillingAccount();
  const { user } = useUser();
  const isSuperAdmin = user?.role === 'super_admin';
  const { toast } = useToast();
  const router = useRouter();
  const searchParams = useSearchParams();
  const checkout = searchParams.get('checkout');
  const handledCheckout = useRef(false);
  const [activating, setActivating] = useState(() => checkout === 'success');

  const [plans, setPlans] = useState<BillingPlan[]>([]);
  const [transactions, setTransactions] = useState<BillingTransaction[]>([]);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [busyPlanId, setBusyPlanId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const billingEnabled = overview?.billing_enabled === true;

  const loadAccountData = useCallback(async () => {
    try {
      const [planList, txList] = await Promise.all([listAccountPlans(), listAccountTransactions()]);
      setPlans(planList);
      setTransactions(txList);
      setLoadError(null);
    } catch (err) {
      setLoadError(errorMessage(err));
    }
  }, []);

  useEffect(() => {
    // IIFE so the deferred setState inside loadAccountData is not read as a synchronous set.
    if (billingEnabled) void (async () => { await loadAccountData(); })();
  }, [billingEnabled, loadAccountData]);

  // Reports the result of a Stripe checkout once, then drops the query from the URL.
  useEffect(() => {
    if (handledCheckout.current || (checkout !== 'success' && checkout !== 'canceled')) return;
    handledCheckout.current = true;
    if (checkout === 'success') {
      toast({ title: 'Payment received. Your plan updates in a moment.', variant: 'success' });
    } else {
      toast({ title: 'Checkout canceled. Nothing was charged.', variant: 'info' });
    }
    void reload();
    void loadAccountData();
    router.replace(BILLING_PATH);
  }, [checkout, toast, reload, loadAccountData, router]);

  // After a paid checkout, pulls from Stripe until the plan lands or about a minute passes.
  const hasPlan = Boolean(overview?.subscription);
  const showActivating = activating && !hasPlan;
  useEffect(() => {
    if (!showActivating) return;
    let tries = 0;
    const timer = window.setInterval(() => {
      tries += 1;
      void (async () => {
        try {
          await syncBillingAccount();
        } catch {
          // the webhook or the next poll catches it
        }
        await reload();
        if (tries >= ACTIVATING_TRIES) setActivating(false);
      })();
    }, ACTIVATING_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [showActivating, reload]);

  // A plan paid through Stripe changes in its portal; checkout is for a first plan and for packs
  const changesInPortal = overview?.subscription?.source === 'stripe';

  const handleChoose = async (plan: BillingPlan) => {
    setActionError(null);
    setBusyPlanId(plan.id);
    try {
      const { url } = plan.kind === 'plan' && changesInPortal ? await openBillingPortal() : await startCheckout(plan.id);
      window.location.assign(url);
    } catch (err) {
      setActionError(errorMessage(err));
      setBusyPlanId(null);
    }
  };

  const handleRefresh = async () => {
    setActionError(null);
    setBusy(true);
    try {
      await syncBillingAccount();
      await reload();
      toast({ title: 'Refreshed from Stripe.', variant: 'success' });
    } catch (err) {
      setActionError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleManage = async () => {
    setActionError(null);
    setBusy(true);
    try {
      const { url } = await openBillingPortal();
      window.location.assign(url);
    } catch (err) {
      setActionError(errorMessage(err));
      setBusy(false);
    }
  };

  const handleCancel = async (subscriptionId: string) => {
    setActionError(null);
    setBusy(true);
    try {
      await cancelAccountSubscription(subscriptionId);
      toast({ title: 'Subscription cancels at the end of the period.', variant: 'success' });
      await reload();
    } catch (err) {
      setActionError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (isSuperAdmin) {
    return (
      <div className="card p-6">
        <h2 className="text-lg font-semibold text-primary mb-1">The operator&apos;s organization is not billed</h2>
        <p className="text-secondary">
          Billing applies to the organizations on this deployment. Manage it under{' '}
          <Link href="/settings/billing" className="text-info">Settings, Billing</Link>.
        </p>
      </div>
    );
  }

  if (error && !overview) {
    return <ErrorState title="Billing could not load" message={error} onRetry={() => void reload()} />;
  }

  if (!overview) {
    return <LoadingState message="Loading billing..." />;
  }

  if (!overview.billing_enabled) {
    return (
      <div className="card p-6">
        <h2 className="text-lg font-semibold text-primary mb-1">Billing is not enabled</h2>
        <p className="text-secondary">Billing is not enabled on this deployment.</p>
      </div>
    );
  }

  const trialDays = overview.trials_enabled ? overview.trial_days : null;
  const currentPlanId = overview.plan ? overview.plan.id : null;

  return (
    <div className="space-y-8">
      <AccessCallout access={overview.access} />

      {actionError && (
        <div className="alert alert-error" role="alert">
          <p className="alert-error-text">{actionError}</p>
        </div>
      )}
      {loadError && (
        <div className="alert alert-error" role="alert">
          <p className="alert-error-text">{loadError}</p>
        </div>
      )}

      <CurrentPlanCard overview={overview} busy={busy} activating={showActivating} onManage={handleManage} onRefresh={handleRefresh} onCancel={handleCancel} />

      <UsageTable overview={overview} />

      <PlanCatalog
        title="Plans"
        plans={plans.filter((plan) => plan.kind === 'plan')}
        actionLabel={changesInPortal ? 'Change plan' : 'Choose'}
        busyLabel={changesInPortal ? 'Opening portal...' : 'Opening checkout...'}
        currentPlanId={currentPlanId}
        trialDays={trialDays}
        busyPlanId={busyPlanId}
        onChoose={handleChoose}
        name={usageName(overview)}
      />

      <PlanCatalog
        title="Add-on packs"
        plans={plans.filter((plan) => plan.kind === 'addon')}
        actionLabel="Buy"
        currentPlanId={null}
        trialDays={null}
        busyPlanId={busyPlanId}
        onChoose={handleChoose}
        name={usageName(overview)}
      />

      <AddonSubscriptions addons={overview.addons} plans={plans} />

      <TransactionsTable transactions={transactions} />
    </div>
  );
}

export default function OrganizationBillingPage() {
  return (
    <Suspense fallback={<LoadingState message="Loading billing..." />}>
      <BillingContent />
    </Suspense>
  );
}
