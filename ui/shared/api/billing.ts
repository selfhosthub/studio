// ui/shared/api/billing.ts

import { apiRequest, publicApiRequest } from './core';

export type PlanKind = 'plan' | 'addon';
export type BillingInterval = 'monthly' | 'yearly' | 'one_time';
export type QuotaName = 'users' | 'workflows' | 'executions_per_month' | 'storage_mb' | 'providers';
export type AccessState = 'open' | 'grace' | 'locked';

export const QUOTA_NAMES: QuotaName[] = ['users', 'workflows', 'executions_per_month', 'storage_mb', 'providers'];

export interface PlanQuotas {
  max_users: number | null;
  max_workflows: number | null;
  max_executions_per_month: number | null;
  max_storage_mb: number | null;
  max_providers: number | null;
}

export interface BillingSettings {
  enabled: boolean;
  free_plan_enabled: boolean;
  trials_enabled: boolean;
  trial_days: number;
  quota_grace_hours: number;
  access_grace_days: number;
  pricing_banner_title: string | null;
  pricing_banner_text: string | null;
  usage_name: string | null;
  usage_name_plural: string | null;
  run_rollover: RunRollover;
  run_rollover_cap: number | null;
  run_pack_expiry_months: number | null;
  stripe_configured: boolean;
}

export type RunRollover = 'reset' | 'rollover';

export interface RunCredit {
  kind: 'pack' | 'rollover';
  runs: number;
  remaining: number;
  expires_at: string | null;
}

export type BillingSettingsUpdate = Partial<Omit<BillingSettings, 'stripe_configured'>>;

export interface BillingPlan {
  id: string;
  name: string;
  slug: string;
  kind: PlanKind;
  description: string | null;
  price_cents: number;
  annual_price_cents: number | null;
  currency: string;
  interval: BillingInterval;
  quotas: PlanQuotas;
  is_active: boolean;
  is_default: boolean;
  sort_order: number;
  synced: boolean;
  annual_available: boolean;
  color: string | null;
  color_text?: string | null;
  color_button?: string | null;
  color_button_text?: string | null;
  highlight?: string | null;
  subscribers?: number | null;
  metadata?: Record<string, unknown>;
}

export interface PlanCreate {
  name: string;
  slug: string;
  kind?: PlanKind;
  description?: string | null;
  price_cents?: number;
  annual_price_cents?: number | null;
  color?: string;
  color_text?: string;
  color_button?: string;
  color_button_text?: string;
  highlight?: string;
  currency?: string;
  interval?: BillingInterval;
  quotas?: Partial<PlanQuotas>;
  is_active?: boolean;
  is_default?: boolean;
  sort_order?: number;
  metadata?: Record<string, unknown>;
}

export type PlanUpdate = Partial<Omit<PlanCreate, 'slug' | 'kind' | 'interval'>>;

export interface Subscription {
  id: string;
  organization_id: string;
  plan_id: string;
  status: string;
  source: string;
  started_at: string;
  trial_end: string | null;
  current_period_start: string | null;
  current_period_end: string | null;
  cancel_at_period_end: boolean;
  canceled_at: string | null;
  ended_at: string | null;
  synced_at: string | null;
  billing_interval: BillingInterval | null;
  portal_available: boolean;
}

export interface BillingTransaction {
  id: string;
  organization_id: string;
  kind: string;
  provider: string;
  amount_cents: number;
  currency: string;
  status: string;
  period_start: string | null;
  period_end: string | null;
  receipt_url: string | null;
  reason: string | null;
  occurred_at: string;
}

export interface QuotaUsage {
  quota: QuotaName;
  limit: number | null;
  used: number;
  grace_until: string | null;
  overridden?: boolean;
}

export interface AccessDecision {
  state: AccessState;
  grace_until: string | null;
  reason: string;
}

export interface AccountOverview {
  billing_enabled: boolean;
  free_plan_enabled: boolean;
  trials_enabled: boolean;
  trial_days: number;
  usage_name?: string | null;
  usage_name_plural?: string | null;
  subscription: Subscription | null;
  plan: BillingPlan | null;
  addons: Subscription[];
  quotas: QuotaUsage[];
  run_credits?: RunCredit[];
  window_start: string | null;
  window_end: string | null;
  portal_available: boolean;
  access: AccessDecision;
}

export interface PublicPlans {
  billing_enabled: boolean;
  free_plan_enabled: boolean;
  trials_enabled: boolean;
  trial_days: number;
  banner_title?: string | null;
  banner_text?: string | null;
  usage_name?: string | null;
  usage_name_plural?: string | null;
  plans: BillingPlan[];
}

export interface OrganizationQuota {
  organization_id: string;
  overrides: Record<string, number | null>;
  grace_until: Record<string, string>;
  reason: string | null;
}

export interface QuotaOverrideRecord {
  id: string;
  quota: QuotaName;
  old_value: number | null;
  new_value: number | null;
  reason: string | null;
  actor_id: string | null;
  created_at: string | null;
}

const json = (body: unknown): RequestInit => ({ body: JSON.stringify(body) });

// -- super-admin --

export const getBillingSettings = () => apiRequest<BillingSettings>('/billing/settings');

export const updateBillingSettings = (update: BillingSettingsUpdate) =>
  apiRequest<BillingSettings>('/billing/settings', { method: 'PATCH', ...json(update) });

// Whether visitors can create accounts, kept with the site settings.
export const updateRegistrationSettings = (allowRegistration: boolean) =>
  apiRequest('/site-content/settings/registration', { method: 'PUT', ...json({ allow_registration: allowRegistration }) });

export const listBillingPlans = (activeOnly = false) =>
  apiRequest<BillingPlan[]>(`/billing/plans?active_only=${activeOnly}`);

export const createBillingPlan = (plan: PlanCreate) =>
  apiRequest<BillingPlan>('/billing/plans', { method: 'POST', ...json(plan) });

export const updateBillingPlan = (planId: string, update: PlanUpdate) =>
  apiRequest<BillingPlan>(`/billing/plans/${planId}`, { method: 'PATCH', ...json(update) });

export const deleteBillingPlan = (planId: string) =>
  apiRequest<void>(`/billing/plans/${planId}`, { method: 'DELETE' });

export interface OpenSubscription extends Subscription {
  organization_name: string;
}

export type OpenSubscriptionSort = 'organization' | 'plan' | 'status' | 'started_at' | 'current_period_end';

export interface OpenSubscriptionParams {
  search?: string;
  status?: string;
  plan_id?: string;
  sort_by?: OpenSubscriptionSort;
  sort_order?: 'asc' | 'desc';
  skip?: number;
  limit?: number;
}

export interface OpenSubscriptionPage {
  items: OpenSubscription[];
  total: number;
  skip: number;
  limit: number;
}

export interface BillingSummary {
  enabled: boolean;
  revenue_30d: Record<string, number>;
  active: number;
  trialing: number;
  past_due: number;
  inactive: number;
}

// Revenue over the last 30 days and open subscription counts, for the super admin's dashboard.
export const getBillingSummary = () => apiRequest<BillingSummary>('/billing/summary');

// One page of the subscriptions that have not ended, across all organizations.
export const listOpenSubscriptions = (params: OpenSubscriptionParams = {}) => {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== '') query.set(key, String(value));
  });
  const qs = query.toString();
  return apiRequest<OpenSubscriptionPage>(`/billing/subscriptions${qs ? `?${qs}` : ''}`);
};

export const listOrganizationSubscriptions = (organizationId: string) =>
  apiRequest<Subscription[]>(`/billing/organizations/${organizationId}/subscriptions`);

// Super-admin only: reads one organization's subscriptions from Stripe now, then lists them.
export const syncOrganizationSubscriptions = (organizationId: string) =>
  apiRequest<Subscription[]>(`/billing/organizations/${organizationId}/sync`, { method: 'POST' });

export const assignManualSubscription = (
  organizationId: string,
  body: { plan_id: string; reason: string; started_at?: string; until?: string }
) =>
  apiRequest<Subscription>(`/billing/organizations/${organizationId}/manual-subscription`, {
    method: 'POST',
    ...json(body),
  });

export const grantFreePeriod = (
  organizationId: string,
  body: { plan_id: string; until: string; reason: string }
) =>
  apiRequest<Subscription>(`/billing/organizations/${organizationId}/grant`, {
    method: 'POST',
    ...json(body),
  });

export const endSubscription = (subscriptionId: string, reason: string) =>
  apiRequest<Subscription>(`/billing/subscriptions/${subscriptionId}/end`, {
    method: 'POST',
    ...json({ reason }),
  });

export const listOrganizationTransactions = (organizationId: string, limit = 100) =>
  apiRequest<BillingTransaction[]>(`/billing/organizations/${organizationId}/transactions?limit=${limit}`);

export const getOrganizationUsage = (organizationId: string) =>
  apiRequest<QuotaUsage[]>(`/quotas/organizations/${organizationId}`);

export const setQuotaOverride = (
  organizationId: string,
  body: { quota: QuotaName; value: number | null; reason: string }
) =>
  apiRequest<OrganizationQuota>(`/quotas/organizations/${organizationId}/overrides`, {
    method: 'PUT',
    ...json(body),
  });

export const clearQuotaOverride = (organizationId: string, quota: QuotaName, reason: string) =>
  apiRequest<OrganizationQuota>(`/quotas/organizations/${organizationId}/overrides/${quota}`, {
    method: 'DELETE',
    ...json({ reason }),
  });

export const resetOrganizationUsage = (organizationId: string, reason: string) =>
  apiRequest<{ removed: number }>(`/quotas/organizations/${organizationId}/usage/reset`, {
    method: 'POST',
    ...json({ reason }),
  });

export const listQuotaHistory = (organizationId: string) =>
  apiRequest<QuotaOverrideRecord[]>(`/quotas/organizations/${organizationId}/history`);

// -- the organization's own account --

export const getBillingAccount = () => apiRequest<AccountOverview>('/billing/account');

export const listAccountPlans = () => apiRequest<BillingPlan[]>('/billing/account/plans');

export const startCheckout = (planId: string, annual = false) =>
  apiRequest<{ url: string }>('/billing/account/checkout', {
    method: 'POST',
    ...json({ plan_id: planId, annual }),
  });

export const openBillingPortal = () =>
  apiRequest<{ url: string }>('/billing/account/portal', { method: 'POST' });

// Reads the organization's subscriptions from Stripe now and returns the refreshed account.
export const syncBillingAccount = () =>
  apiRequest<AccountOverview>('/billing/account/sync', { method: 'POST' });

export const cancelAccountSubscription = (subscriptionId: string) =>
  apiRequest<Subscription>(`/billing/account/subscriptions/${subscriptionId}/cancel`, { method: 'POST' });

export const listAccountTransactions = (limit = 100) =>
  apiRequest<BillingTransaction[]>(`/billing/account/transactions?limit=${limit}`);

// -- public --

export const getPublicPlans = () => publicApiRequest<PublicPlans>('/public/plans');
