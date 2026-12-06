// ui/app/(authenticated)/organizations/[id]/billing/hooks/useOrgBilling.ts

'use client';

import { useCallback, useEffect, useState } from 'react';
import {
  getOrganizationUsage,
  listBillingPlans,
  listOrganizationSubscriptions,
  listOrganizationTransactions,
  listQuotaHistory,
  type BillingPlan,
  type BillingTransaction,
  type QuotaOverrideRecord,
  type QuotaUsage,
  type Subscription,
} from '@/shared/api';
import { errorMessage } from '@/app/(authenticated)/settings/billing/format';

export function useOrgBilling(orgId: string, enabled: boolean) {
  const [usage, setUsage] = useState<QuotaUsage[]>([]);
  const [history, setHistory] = useState<QuotaOverrideRecord[]>([]);
  const [transactions, setTransactions] = useState<BillingTransaction[]>([]);
  const [subscriptions, setSubscriptions] = useState<Subscription[]>([]);
  const [plans, setPlans] = useState<BillingPlan[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Loads the organization's open subscriptions.
  const fetchSubscriptions = useCallback(() => listOrganizationSubscriptions(orgId), [orgId]);

  // Requests every section for the organization.
  const request = useCallback(
    () =>
      Promise.all([
        getOrganizationUsage(orgId),
        listQuotaHistory(orgId),
        listOrganizationTransactions(orgId),
        fetchSubscriptions(),
        listBillingPlans(false),
      ]),
    [orgId, fetchSubscriptions]
  );

  // Stores a completed request.
  const apply = useCallback(
    ([u, h, t, s, p]: [QuotaUsage[], QuotaOverrideRecord[], BillingTransaction[], Subscription[], BillingPlan[]]) => {
      setUsage(u);
      setHistory(h);
      setTransactions(t);
      setSubscriptions(s);
      setPlans(p);
      setLoading(false);
    },
    []
  );

  // Stores a failed request.
  const fail = useCallback((err: unknown) => {
    setError(errorMessage(err));
    setLoading(false);
  }, []);

  // Shows the spinner and loads again, for a retry.
  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    return request().then(apply, fail);
  }, [request, apply, fail]);

  // Refreshes usage and override history after an override or a reset.
  const refreshQuotas = useCallback(async () => {
    const [u, h] = await Promise.all([getOrganizationUsage(orgId), listQuotaHistory(orgId)]);
    setUsage(u);
    setHistory(h);
  }, [orgId]);

  // Refreshes subscriptions, transactions and usage after a subscription change.
  const refreshSubscriptions = useCallback(async () => {
    const [s, t, u] = await Promise.all([
      fetchSubscriptions(),
      listOrganizationTransactions(orgId),
      getOrganizationUsage(orgId),
    ]);
    setSubscriptions(s);
    setTransactions(t);
    setUsage(u);
  }, [orgId, fetchSubscriptions]);

  useEffect(() => {
    if (enabled) request().then(apply, fail);
  }, [enabled, request, apply, fail]);

  return { usage, history, transactions, subscriptions, plans, loading, error, load, refreshQuotas, refreshSubscriptions };
}
