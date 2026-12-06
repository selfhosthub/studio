// ui/app/(authenticated)/settings/billing/hooks/useBillingAdmin.ts

'use client';

import { useCallback, useEffect, useState } from 'react';
import {
  getBillingSettings,
  getPublicRegistrationSettings,
  listBillingPlans,
  type BillingPlan,
  type BillingSettings,
} from '@/shared/api';
import { errorMessage } from '../format';

export function useBillingAdmin(enabled: boolean) {
  const [settings, setSettings] = useState<BillingSettings | null>(null);
  const [allowRegistration, setAllowRegistration] = useState(true);
  const [plans, setPlans] = useState<BillingPlan[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Requests settings, every plan and the sign-up switch together.
  const request = useCallback(
    () =>
      Promise.all([
        getBillingSettings(),
        listBillingPlans(false),
        getPublicRegistrationSettings().then((r) => r.allow_registration !== false),
      ]),
    []
  );

  // Stores a completed request.
  const apply = useCallback(
    ([nextSettings, nextPlans, nextAllowRegistration]: [BillingSettings, BillingPlan[], boolean]) => {
      setSettings(nextSettings);
      setAllowRegistration(nextAllowRegistration);
      setPlans(nextPlans);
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

  // Reloads the plan list after a create or edit.
  const reloadPlans = useCallback(async () => {
    setPlans(await listBillingPlans(false));
  }, []);

  useEffect(() => {
    if (enabled) request().then(apply, fail);
  }, [enabled, request, apply, fail]);

  return { settings, setSettings, allowRegistration, setAllowRegistration, plans, loading, error, load, reloadPlans };
}
