// ui/features/billing/useBillingAccount.tsx

'use client';

import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { getBillingAccount, type AccountOverview } from '@/shared/api';
import { useUser } from '@/entities/user';
import { errorMessage } from './format';

export interface BillingAccountState {
  overview: AccountOverview | null;
  loading: boolean;
  error: string | null;
  reload: () => Promise<void>;
}

const BillingAccountContext = createContext<BillingAccountState | null>(null);

// Loads the organization's billing account once for admins and shares it with the dashboard.
export function BillingAccountProvider({ children }: { children: React.ReactNode }) {
  const { user } = useUser();
  // Only an organization admin has a billing account; the operator's own organization is never billed.
  const canManage = user?.role === 'admin';
  const userId = user?.id;
  const [overview, setOverview] = useState<AccountOverview | null>(null);
  const [pending, setPending] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    if (!canManage) return;
    setPending(true);
    try {
      setOverview(await getBillingAccount());
      setError(null);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setPending(false);
    }
  }, [canManage]);

  useEffect(() => {
    // Reloads when the signed-in person changes; IIFE so the deferred setState is not read as a synchronous set.
    void (async () => { await reload(); })();
  }, [reload, userId]);

  const value: BillingAccountState = {
    overview: canManage ? overview : null,
    loading: canManage && pending,
    error: canManage ? error : null,
    reload,
  };

  return <BillingAccountContext.Provider value={value}>{children}</BillingAccountContext.Provider>;
}

// Reads the billing account shared by BillingAccountProvider.
export function useBillingAccount(): BillingAccountState {
  const context = useContext(BillingAccountContext);
  if (!context) throw new Error('useBillingAccount must be used inside BillingAccountProvider');
  return context;
}
