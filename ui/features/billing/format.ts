// ui/features/billing/format.ts

import { QUOTA_NAMES, type BillingPlan, type PlanQuotas, type PublicPlans, type QuotaName, type QuotaUsage } from '@/shared/api';
import { formatDate } from '@/shared/lib/dateFormatter';

export const BILLING_PATH = '/organization/manage/billing';
export const UNLIMITED = 'Unlimited';
export const QUOTA_WARNING_RATIO = 0.8;
const MB_PER_GB = 1024;

export const QUOTA_LABELS: Record<QuotaName, string> = {
  users: 'Users',
  workflows: 'Workflows',
  executions_per_month: 'Runs per month',
  storage_mb: 'Storage',
  providers: 'Providers',
};

const INTERVAL_WORDS: Record<string, string> = {
  monthly: 'month',
  yearly: 'year',
  one_time: 'one time',
};

// Maps a quota name to its plan field.
export const quotaField = (quota: QuotaName): keyof PlanQuotas => `max_${quota}` as keyof PlanQuotas;

// Formats integer cents in the given currency, or a plain amount for an unknown code.
export function formatPrice(cents: number, currency: string): string {
  const code = currency.toUpperCase();
  try {
    return new Intl.NumberFormat('en-US', { style: 'currency', currency: code }).format(cents / 100);
  } catch {
    return `${(cents / 100).toFixed(2)} ${code}`;
  }
}

// True when the plan costs money.
export const isPaidPlan = (plan: BillingPlan): boolean => plan.price_cents > 0;

export const FREE = 'Free';

// The plan's trial days when it has a trial: a free plan's free window, or a paid recurring plan's trial on checkout.
export function planTrialDays(plan: BillingPlan): number | null {
  if (plan.kind !== 'plan' || !plan.trial_days || plan.trial_days <= 0) return null;
  if (isPaidPlan(plan) && plan.interval === 'one_time') return null;
  return plan.trial_days;
}

// Names the billing interval in words.
export const intervalWord = (interval: string): string => INTERVAL_WORDS[interval] ?? interval;

// Splits a plan's price into the amount and what it is per, such as $19.00 and /month; a $0 plan is Free with nothing per.
export function planPriceParts(plan: BillingPlan): { amount: string; per: string } {
  if (!isPaidPlan(plan)) return { amount: FREE, per: '' };
  const amount = formatPrice(plan.price_cents, plan.currency);
  if (plan.interval === 'one_time') return { amount, per: 'one time' };
  return { amount, per: `/${intervalWord(plan.interval)}` };
}

// Shows a plan's price with its interval; a $0 plan shows Free.
export function formatPlanPrice(plan: BillingPlan): string {
  if (!isPaidPlan(plan)) return FREE;
  const { amount, per } = planPriceParts(plan);
  return plan.interval === 'one_time' ? `${amount} ${per}` : `${amount} / ${intervalWord(plan.interval)}`;
}

export { READABLE_CONTRAST, contrastRatio, readableTextOn } from '@/shared/lib/color';

const MONTHS_PER_YEAR = 12;

export interface AnnualPricing {
  annualCents: number;
  perMonthCents: number;
  savingsCents: number;
  savingsPercent: number;
}

// The yearly price of a monthly plan, what it works out to per month, and what it saves over twelve months.
export function annualPricing(plan: BillingPlan): AnnualPricing | null {
  if (!plan.annual_available || !plan.annual_price_cents) return null;
  const twelveMonths = plan.price_cents * MONTHS_PER_YEAR;
  const savingsCents = Math.max(0, twelveMonths - plan.annual_price_cents);
  return {
    annualCents: plan.annual_price_cents,
    perMonthCents: Math.round(plan.annual_price_cents / MONTHS_PER_YEAR),
    savingsCents,
    savingsPercent: twelveMonths > 0 ? Math.round((savingsCents / twelveMonths) * 100) : 0,
  };
}

// The largest yearly saving among the plans, as a whole percent.
export const bestAnnualSavingsPercent = (plans: BillingPlan[]): number =>
  Math.max(0, ...plans.map((plan) => annualPricing(plan)?.savingsPercent ?? 0));

// The plans a visitor can sign up for: billing on, base plans only.
export function signupPlans(data: PublicPlans | null): BillingPlan[] {
  if (!data?.billing_enabled) return [];
  return data.plans.filter((plan) => plan.kind === 'plan');
}

// Shows a whole number with thousands separators.
export const formatCount = (value: number): string => value.toLocaleString('en-US');

// Shows a storage size in MB as MB or GB.
export function formatStorage(mb: number): string {
  if (mb < MB_PER_GB) return `${formatCount(mb)} MB`;
  return `${formatCount(Math.round((mb / MB_PER_GB) * 10) / 10)} GB`;
}

// Shows a quota value, with null as unlimited.
export function formatQuotaValue(quota: QuotaName, value: number | null): string {
  if (value === null) return UNLIMITED;
  return quota === 'storage_mb' ? formatStorage(value) : formatCount(value);
}

export interface UsageName {
  one: string;
  many: string;
}

export const DEFAULT_USAGE_NAME: UsageName = { one: 'run', many: 'runs' };

// What one run is called to customers, from the deployment's billing settings; runs when unset.
export function usageName(source: { usage_name?: string | null; usage_name_plural?: string | null } | null | undefined): UsageName {
  const one = source?.usage_name?.trim();
  const many = source?.usage_name_plural?.trim();
  if (!one && !many) return DEFAULT_USAGE_NAME;
  return { one: one || many || DEFAULT_USAGE_NAME.one, many: many || `${one}s` };
}

// A quota's column label, with the runs quota in the deployment's own words.
export function quotaLabel(quota: QuotaName, name: UsageName = DEFAULT_USAGE_NAME): string {
  if (quota !== 'executions_per_month') return QUOTA_LABELS[quota];
  return `${name.many.charAt(0).toUpperCase()}${name.many.slice(1)} per month`;
}

// Describes a plan quota in plain words.
export function describeQuota(quota: QuotaName, value: number | null, name: UsageName = DEFAULT_USAGE_NAME): string {
  switch (quota) {
    case 'users':
      return value === null ? 'Unlimited users' : `Up to ${formatCount(value)} ${value === 1 ? 'user' : 'users'}`;
    case 'workflows':
      return value === null ? 'Unlimited workflows' : `Up to ${formatCount(value)} ${value === 1 ? 'workflow' : 'workflows'}`;
    case 'executions_per_month':
      return value === null ? `Unlimited ${name.many}` : `${formatCount(value)} ${value === 1 ? name.one : name.many} a month`;
    case 'storage_mb':
      return value === null ? 'Unlimited storage' : `${formatStorage(value)} storage`;
    case 'providers':
      return value === null ? 'Unlimited providers' : `${formatCount(value)} ${value === 1 ? 'provider' : 'providers'}`;
  }
}

// Describes what an add-on pack adds to one quota, or null when it adds nothing.
export function describeAddonQuota(
  quota: QuotaName,
  value: number | null,
  name: UsageName = DEFAULT_USAGE_NAME,
  oneTime = false
): string | null {
  if (!value) return null;
  if (oneTime && quota === 'executions_per_month') return `Adds ${formatCount(value)} ${value === 1 ? name.one : name.many}, kept until used`;
  const base = describeQuota(quota, value, name);
  return `Adds ${base.startsWith('Up to ') ? base.slice('Up to '.length) : base}`;
}

// Lists a plan's quotas in plain words; an add-on lists only what it adds.
export function planQuotaLines(plan: BillingPlan, name: UsageName = DEFAULT_USAGE_NAME): string[] {
  if (plan.kind === 'addon') {
    return QUOTA_NAMES.map((quota) => describeAddonQuota(quota, plan.quotas[quotaField(quota)], name, plan.interval === 'one_time')).filter(
      (line): line is string => line !== null
    );
  }
  return QUOTA_NAMES.map((quota) => describeQuota(quota, plan.quotas[quotaField(quota)], name));
}

// Shows an optional date as YYYY-MM-DD, or an empty string.
export const formatDay = (value: string | null): string => (value ? formatDate(value, { time: false }) : '');

// True when a quota is near or over its limit, or in its over-limit grace.
export function isQuotaWarning(usage: QuotaUsage): boolean {
  if (usage.grace_until) return true;
  if (usage.limit === null || usage.limit <= 0) return false;
  return usage.used >= usage.limit * QUOTA_WARNING_RATIO;
}

// True when a quota's usage has reached its limit.
export const isQuotaAtLimit = (usage: QuotaUsage): boolean => usage.limit !== null && usage.used >= usage.limit;

// Shows the trial length.
export const trialText = (days: number): string => `${days}-day free trial`;

// Reads the message from a thrown value.
export const errorMessage = (err: unknown): string => (err instanceof Error ? err.message : String(err));

// A timestamp with its time of day, for sync times; empty when there is none.
export const formatMoment = (value: string | null): string => (value ? formatDate(value) : '');

// Runs left across the organization's run credits.
export const creditsLeft = (overview: { run_credits?: { remaining: number }[] } | null | undefined): number =>
  (overview?.run_credits ?? []).reduce((sum, c) => sum + c.remaining, 0);
