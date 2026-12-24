// ui/app/(authenticated)/settings/billing/components/PlanFormModal.tsx

'use client';

import { useState } from 'react';
import { Modal, useConfirm } from '@/shared/ui';
import {
  QUOTA_NAMES,
  createBillingPlan,
  updateBillingPlan,
  type BillingInterval,
  type BillingPlan,
  type PlanKind,
  type PlanQuotas,
  type PlanUpdate,
  type QuotaName,
} from '@/shared/api';
import { INTERVAL_LABELS, QUOTA_LABELS, errorMessage, parseOptionalCount, planChangeNotice, quotaField } from '../format';
import { BILLING_PLAN_FORM_DEFAULTS, PLAN_COLOR_PRESETS, type PlanCardColors } from '@/shared/defaults';
import { readableTextOn } from '@/features/billing';
import { PlanColorsField } from './PlanColorsField';

const [FIRST_PRESET] = PLAN_COLOR_PRESETS;
const STARTER_COLORS: PlanCardColors = {
  color: FIRST_PRESET.color,
  color_text: FIRST_PRESET.color_text,
  color_button: FIRST_PRESET.color_button,
  color_button_text: FIRST_PRESET.color_button_text,
};

const SLUG_PATTERN = /^[a-z0-9][a-z0-9-]*$/;
const PRICE_PATTERN = /^\d+(\.\d{1,2})?$/;
const SORT_PATTERN = /^-?\d+$/;
const INTERVALS: BillingInterval[] = ['monthly', 'yearly', 'one_time'];

interface PlanForm {
  name: string;
  slug: string;
  kind: PlanKind;
  description: string;
  price: string;
  annual_price: string;
  use_color: boolean;
  colors: PlanCardColors;
  highlight: string;
  currency: string;
  interval: BillingInterval;
  quotas: Record<QuotaName, string>;
  trial_days: string;
  is_active: boolean;
  sort_order: string;
}

const EMPTY_QUOTAS: Record<QuotaName, string> = {
  users: '',
  workflows: '',
  executions_per_month: '',
  storage_mb: '',
  providers: '',
};

const NEW_PLAN: PlanForm = {
  name: '',
  slug: '',
  kind: BILLING_PLAN_FORM_DEFAULTS.kind,
  description: '',
  price: BILLING_PLAN_FORM_DEFAULTS.price,
  annual_price: '',
  use_color: false,
  colors: STARTER_COLORS,
  highlight: '',
  currency: BILLING_PLAN_FORM_DEFAULTS.currency,
  interval: BILLING_PLAN_FORM_DEFAULTS.interval,
  quotas: EMPTY_QUOTAS,
  trial_days: BILLING_PLAN_FORM_DEFAULTS.trialDays,
  is_active: BILLING_PLAN_FORM_DEFAULTS.isActive,
  sort_order: BILLING_PLAN_FORM_DEFAULTS.sortOrder,
};

// Fills the form from an existing plan.
function fromPlan(plan: BillingPlan): PlanForm {
  const quotas = { ...EMPTY_QUOTAS };
  for (const q of QUOTA_NAMES) {
    const value = plan.quotas[quotaField(q)];
    quotas[q] = value === null ? '' : String(value);
  }
  return {
    name: plan.name,
    slug: plan.slug,
    kind: plan.kind,
    description: plan.description ?? '',
    price: (plan.price_cents / 100).toFixed(2),
    annual_price: plan.annual_price_cents ? (plan.annual_price_cents / 100).toFixed(2) : '',
    use_color: plan.color !== null,
    colors: plan.color
      ? {
          color: plan.color,
          color_text: plan.color_text ?? readableTextOn(plan.color),
          color_button: plan.color_button ?? '',
          color_button_text: plan.color_button_text ?? '',
        }
      : STARTER_COLORS,
    highlight: plan.highlight ?? '',
    currency: plan.currency,
    interval: plan.interval,
    quotas,
    trial_days: plan.trial_days === null ? '' : String(plan.trial_days),
    is_active: plan.is_active,
    sort_order: String(plan.sort_order),
  };
}

// Fills the form from a plan as a new, inactive copy.
function copyForm(plan: BillingPlan): PlanForm {
  return { ...fromPlan(plan), name: `${plan.name} copy`, slug: `${plan.slug}-copy`, is_active: false };
}

type PlanFields = Required<Omit<PlanUpdate, 'metadata'>>;

// True when the form describes a paid monthly plan, the only kind that sells a yearly price.
const offersAnnual = (form: PlanForm) =>
  form.kind === 'plan' && form.interval === 'monthly' && Number(form.price.trim()) > 0;

// True when the form's price is above zero.
const isPriced = (form: PlanForm) => Number(form.price.trim()) > 0;

// True when the form describes a base plan, the only kind with trial days.
const hasTrialField = (form: PlanForm) => form.kind === 'plan';

// Checks the form and builds the shared request fields, or returns the first problem.
function validate(form: PlanForm, creating: boolean): { error: string } | { fields: PlanFields } {
  if (!form.name.trim()) return { error: 'Name is required.' };
  if (creating && !SLUG_PATTERN.test(form.slug)) {
    return { error: 'Slug must use lowercase letters, digits and hyphens, and start with a letter or digit.' };
  }
  if (!PRICE_PATTERN.test(form.price.trim())) return { error: 'Price must be a dollar amount like 12 or 12.50.' };
  const annual = form.annual_price.trim();
  if (annual && !PRICE_PATTERN.test(annual)) return { error: 'Annual price must be a dollar amount like 120 or 120.50.' };
  if (annual && Number(annual) > 0 && !offersAnnual(form)) {
    return { error: 'An annual price needs a paid monthly plan.' };
  }
  if (!form.currency.trim()) return { error: 'Currency is required.' };
  if (!SORT_PATTERN.test(form.sort_order.trim())) return { error: 'Sort order must be a whole number.' };
  const trial = form.trial_days.trim();
  if (trial && !/^\d+$/.test(trial)) return { error: 'Trial days must be a whole number or empty.' };
  if (hasTrialField(form) && !isPriced(form) && trial === '0') {
    return { error: 'A free plan has no end when trial days is empty; enter a number of days above 0 or leave it empty.' };
  }
  const quotas = {} as PlanQuotas;
  for (const q of QUOTA_NAMES) {
    const parsed = parseOptionalCount(form.quotas[q]);
    if (!parsed.ok) return { error: `${QUOTA_LABELS[q]} must be a whole number or empty for unlimited.` };
    quotas[quotaField(q)] = parsed.value;
  }
  return {
    fields: {
      name: form.name.trim(),
      description: form.description.trim() ? form.description.trim() : null,
      price_cents: Math.round(Number(form.price.trim()) * 100),
      annual_price_cents: annual ? Math.round(Number(annual) * 100) : 0,
      color: form.use_color ? form.colors.color : '',
      color_text: form.use_color ? form.colors.color_text : '',
      color_button: form.use_color ? form.colors.color_button : '',
      color_button_text: form.use_color ? form.colors.color_button_text : '',
      highlight: form.highlight.trim(),
      currency: form.currency.trim().toLowerCase(),
      quotas,
      trial_days: hasTrialField(form) && trial ? Number(trial) : null,
      is_active: form.is_active,
      sort_order: Number(form.sort_order.trim()),
      kind: form.kind,
      interval: form.interval,
    },
  };
}

interface PlanFormModalProps {
  isOpen: boolean;
  plan: BillingPlan | null;
  copyOf?: BillingPlan;
  onClose: () => void;
  onSaved: () => void;
}

export function PlanFormModal({ isOpen, plan, copyOf, onClose, onSaved }: PlanFormModalProps) {
  const creating = plan === null;
  // Organizations on the plan pay on its current terms, so its kind and interval stay put.
  const subscribers = plan?.subscribers ?? 0;
  const termsLocked = !creating && subscribers > 0;
  const [form, setForm] = useState<PlanForm>(() => {
    if (plan) return fromPlan(plan);
    return copyOf ? copyForm(copyOf) : NEW_PLAN;
  });
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const confirm = useConfirm();

  const set = <K extends keyof PlanForm>(key: K, value: PlanForm[K]) => setForm((f) => ({ ...f, [key]: value }));
  const setQuota = (q: QuotaName, value: string) => setForm((f) => ({ ...f, quotas: { ...f.quotas, [q]: value } }));

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const result = validate(form, creating);
    if ('error' in result) {
      setError(result.error);
      return;
    }
    const notice = plan ? planChangeNotice(plan, result.fields) : null;
    if (plan && notice) {
      const ok = await confirm({
        title: `Change ${plan.name} for its subscribers?`,
        message: notice,
        confirmLabel: 'Save changes',
        variant: 'warning',
      });
      if (!ok) return;
    }
    setSaving(true);
    setError(null);
    try {
      if (plan) {
        await updateBillingPlan(plan.id, result.fields);
      } else {
        await createBillingPlan({ ...result.fields, slug: form.slug, kind: form.kind, interval: form.interval });
      }
      onSaved();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal isOpen={isOpen} onClose={onClose} title={creating ? (copyOf ? 'Duplicate plan' : 'Create plan') : 'Edit plan'} size="lg" dismissOnOutsideClick={false}>
      <form onSubmit={submit} className="space-y-5 px-6 py-5">
        {termsLocked && (
          <div className="alert-info" data-testid="plan-terms-locked">
            <p className="alert-info-text text-sm">
              {subscribers} organization{subscribers === 1 ? ' is' : 's are'} on this plan, so its kind and interval
              are locked. Duplicate it to offer a different kind or interval.
            </p>
          </div>
        )}
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="plan-name" className="form-label">Name</label>
            <input id="plan-name" className="form-input" value={form.name} onChange={(e) => set('name', e.target.value)} />
          </div>
          <div>
            <label htmlFor="plan-slug" className="form-label">Slug</label>
            <input
              id="plan-slug"
              className={creating ? 'form-input' : 'form-input-readonly'}
              value={form.slug}
              readOnly={!creating}
              onChange={(e) => set('slug', e.target.value)}
            />
          </div>
          <div>
            <label htmlFor="plan-kind" className="form-label">Kind</label>
            <select
              id="plan-kind"
              className="form-select"
              value={form.kind}
              disabled={termsLocked}
              title={termsLocked ? 'Locked while organizations are on this plan' : undefined}
              onChange={(e) => {
                const kind = e.target.value as PlanKind;
                setForm((f) => ({ ...f, kind, interval: kind === 'plan' && f.interval === 'one_time' ? 'monthly' : f.interval }));
              }}
            >
              <option value="plan">Plan</option>
              <option value="addon">Add-on pack</option>
            </select>
          </div>
          <div>
            <label htmlFor="plan-interval" className="form-label">Interval</label>
            <select
              id="plan-interval"
              className="form-select"
              value={form.interval}
              disabled={termsLocked}
              title={termsLocked ? 'Locked while organizations are on this plan' : undefined}
              onChange={(e) => set('interval', e.target.value as BillingInterval)}
            >
              {INTERVALS.filter((i) => i !== 'one_time' || form.kind === 'addon' || form.interval === 'one_time').map((i) => (
                <option key={i} value={i}>{INTERVAL_LABELS[i]}</option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="plan-price" className="form-label">Price (dollars)</label>
            <input id="plan-price" className="form-input" inputMode="decimal" value={form.price} onChange={(e) => set('price', e.target.value)} />
          </div>
          <div>
            <label htmlFor="plan-currency" className="form-label">Currency</label>
            <input id="plan-currency" className="form-input" value={form.currency} onChange={(e) => set('currency', e.target.value)} />
          </div>
          <div className="sm:col-span-2">
            <label htmlFor="plan-highlight" className="form-label">Ribbon (optional)</label>
            <input
              id="plan-highlight"
              className="form-input"
              maxLength={40}
              placeholder="Most popular"
              value={form.highlight}
              onChange={(e) => set('highlight', e.target.value)}
            />
            <p className="form-helper">Words on a ribbon above this plan&apos;s card on the pricing page, like Most popular or Best value. Leave empty for none.</p>
          </div>
          <div className="sm:col-span-2">
            <div className="flex items-center gap-3">
              <input
                id="plan-use-color"
                type="checkbox"
                className="form-checkbox"
                checked={form.use_color}
                onChange={(e) => set('use_color', e.target.checked)}
              />
              <label htmlFor="plan-use-color" className="text-sm font-medium text-primary">Show this plan in color</label>
            </div>
            <p className="form-helper">Pick a preset, then change any color.</p>
            {form.use_color && (
              <div className="mt-3">
                <PlanColorsField value={form.colors} onChange={(colors) => set('colors', colors)} />
              </div>
            )}
          </div>
          {offersAnnual(form) && (
            <div className="sm:col-span-2">
              <label htmlFor="plan-annual-price" className="form-label">Annual price (dollars, optional)</label>
              <input
                id="plan-annual-price"
                className="form-input"
                inputMode="decimal"
                placeholder="Leave empty to sell monthly only"
                value={form.annual_price}
                onChange={(e) => set('annual_price', e.target.value)}
              />
              <p className="form-helper">Billed once a year. The pricing page shows the saving against twelve monthly payments.</p>
            </div>
          )}
        </div>

        <div>
          <label htmlFor="plan-description" className="form-label">Description</label>
          <textarea
            id="plan-description"
            className="form-textarea"
            rows={2}
            value={form.description}
            onChange={(e) => set('description', e.target.value)}
          />
        </div>

        <div>
          <p className="form-label">Quotas</p>
          <p className="form-helper">Leave a quota empty for unlimited.</p>
          <div className="mt-2 grid grid-cols-1 gap-4 sm:grid-cols-3">
            {QUOTA_NAMES.map((q) => (
              <div key={q}>
                <label htmlFor={`plan-quota-${q}`} className="form-label">{QUOTA_LABELS[q]}</label>
                <input
                  id={`plan-quota-${q}`}
                  className="form-input"
                  inputMode="numeric"
                  value={form.quotas[q]}
                  onChange={(e) => setQuota(q, e.target.value)}
                />
              </div>
            ))}
          </div>
        </div>

        {hasTrialField(form) && (
          <div>
            <label htmlFor="plan-trial-days" className="form-label">Trial days (optional)</label>
            <input
              id="plan-trial-days"
              className="form-input"
              inputMode="numeric"
              placeholder={isPriced(form) ? 'No trial' : 'Free with no end'}
              value={form.trial_days}
              onChange={(e) => set('trial_days', e.target.value)}
            />
            <p className="form-helper">
              {isPriced(form)
                ? 'Days the Stripe trial lasts at checkout. Leave empty for no trial.'
                : 'Days an organization is free, counted from its creation, before it is locked to the billing page. Leave empty for free with no end.'}
            </p>
          </div>
        )}

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <label className="flex items-center gap-2 text-sm text-primary">
            <input type="checkbox" className="form-checkbox" checked={form.is_active} onChange={(e) => set('is_active', e.target.checked)} />
            Active
          </label>
          <div>
            <label htmlFor="plan-sort" className="form-label">Sort order</label>
            <input id="plan-sort" className="form-input" inputMode="numeric" value={form.sort_order} onChange={(e) => set('sort_order', e.target.value)} />
          </div>
        </div>

        {error && <p className="text-sm text-danger">{error}</p>}

        <div className="flex justify-end gap-3">
          <button type="button" className="btn-cancel" onClick={onClose}>Cancel</button>
          <button type="submit" className="btn-primary" disabled={saving}>
            {saving ? 'Saving...' : creating ? 'Create' : 'Save'}
          </button>
        </div>
      </form>
    </Modal>
  );
}
