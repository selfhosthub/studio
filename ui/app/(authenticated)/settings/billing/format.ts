// ui/app/(authenticated)/settings/billing/format.ts

import { QUOTA_NAMES, type BillingPlan, type PlanUpdate, type QuotaName } from '@/shared/api';
import {
  QUOTA_LABELS as BASE_QUOTA_LABELS,
  UNLIMITED,
  formatCount,
  formatPlanPrice,
  formatPrice,
  formatQuotaValue,
  quotaField,
} from '@/features/billing/format';
import { formatDate } from '@/shared/lib/dateFormatter';

export { errorMessage, formatPrice, quotaField } from '@/features/billing/format';

const NO_DATE = 'None';

// Admin tables show storage in MB, so the label names the unit.
export const QUOTA_LABELS: Record<QuotaName, string> = { ...BASE_QUOTA_LABELS, storage_mb: 'Storage (MB)' };

export const INTERVAL_LABELS: Record<string, string> = {
  monthly: 'Monthly',
  yearly: 'Yearly',
  one_time: 'One time',
};

// Shows a quota limit, with null as unlimited.
export const formatLimit = (value: number | null): string => (value === null ? UNLIMITED : String(value));

// Shows an optional date as YYYY-MM-DD.
export const formatDay = (value: string | null): string => (value ? formatDate(value, { time: false }) : NO_DATE);

// Turns a YYYY-MM-DD input value into a UTC midnight timestamp.
export const dayToIso = (day: string): string => `${day}T00:00:00Z`;

// A limit as the plans table shows it, with + on a pack and none for what a pack does not add.
function showLimit(addon: boolean, quota: QuotaName, value: number | null): string {
  if (value === null || (addon && value === 0)) return addon ? 'none' : UNLIMITED;
  return `${addon ? '+' : ''}${formatQuotaValue(quota, value)}`;
}

// The confirm message for saving a plan organizations are on, or null when nothing they have changes.
export function planChangeNotice(plan: BillingPlan, update: PlanUpdate): string | null {
  const subscribers = plan.subscribers ?? 0;
  if (subscribers === 0) return null;
  const addon = plan.kind === 'addon';
  const limits = QUOTA_NAMES.flatMap((q) => {
    const before = plan.quotas[quotaField(q)];
    const after = update.quotas ? (update.quotas[quotaField(q)] ?? null) : before;
    return before === after ? [] : [`${BASE_QUOTA_LABELS[q]}: ${showLimit(addon, q, before)} to ${showLimit(addon, q, after)}`];
  });
  const prices: string[] = [];
  const price = update.price_cents ?? plan.price_cents;
  if (price !== plan.price_cents) {
    prices.push(`They keep paying ${formatPlanPrice(plan)}; new sign-ups pay ${formatPlanPrice({ ...plan, price_cents: price })}.`);
  }
  const annualBefore = plan.annual_price_cents ?? 0;
  const annualAfter = update.annual_price_cents ?? annualBefore;
  if (annualAfter !== annualBefore) {
    prices.push(
      annualAfter
        ? `Yearly subscribers keep their price; new yearly sign-ups pay ${formatPrice(annualAfter, plan.currency)} / year.`
        : 'Yearly subscribers keep their price; new sign-ups can no longer pay yearly.'
    );
  }
  if (limits.length === 0 && prices.length === 0) return null;
  const who = subscribers === 1 ? '1 organization is' : `${formatCount(subscribers)} organizations are`;
  const parts = [`${who} on ${plan.name}.`];
  if (limits.length) parts.push('', 'Their limits change as soon as you save:', ...limits, '', 'Their admins get a notification.');
  if (prices.length) parts.push('', ...prices);
  return parts.join('\n');
}

// Parses an optional whole number field: empty is null, anything else must be a non-negative integer.
export function parseOptionalCount(raw: string): { ok: true; value: number | null } | { ok: false } {
  const text = raw.trim();
  if (text === '') return { ok: true, value: null };
  if (!/^\d+$/.test(text)) return { ok: false };
  return { ok: true, value: Number(text) };
}
