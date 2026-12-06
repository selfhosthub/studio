// ui/app/pricing/page.tsx

'use client';

import { useEffect, useState, type CSSProperties } from 'react';
import Link from 'next/link';
import { Check, CircleCheck, Lock, Minus, Sparkles } from 'lucide-react';
import { Navbar, Footer } from '@/widgets/layout';
import { useBranding } from '@/entities/organization';
import { brandButtonVars } from '@/shared/lib/color';
import { LoadingState } from '@/shared/ui';
import { QUOTA_NAMES, getPublicPlans, type BillingPlan, type PublicPlans } from '@/shared/api';
import {
  annualPricing,
  bestAnnualSavingsPercent,
  formatPrice,
  formatQuotaValue,
  isPaidPlan,
  planPriceParts,
  planQuotaLines,
  quotaField,
  quotaLabel,
  readableTextOn,
  usageName,
  type UsageName,
  signupPlans,
  trialText,
} from '@/features/billing';

type Cycle = 'monthly' | 'annual';

// True when the plan starts with the deployment's free trial.
const hasTrial = (plan: BillingPlan, trialDays: number | null): trialDays is number =>
  trialDays !== null && trialDays > 0 && isPaidPlan(plan) && plan.interval !== 'one_time';

// Where a plan's sign-up button goes, carrying the yearly choice when it applies.
function signupHref(plan: BillingPlan, annual: boolean): string {
  const params = new URLSearchParams({ plan: plan.slug });
  if (annual) params.set('billing', 'annual');
  return `/register?${params.toString()}`;
}

// Names the sign-up button for a plan.
function ctaText(plan: BillingPlan, trialDays: number | null): string {
  if (!isPaidPlan(plan)) return 'Start free';
  if (hasTrial(plan, trialDays)) return `Start ${trialDays}-day trial`;
  return `Get ${plan.name}`;
}

function CycleToggle({ cycle, onChange, savings }: { cycle: Cycle; onChange: (c: Cycle) => void; savings: number }) {
  const option = (value: Cycle, label: string) => (
    <button
      type="button"
      aria-pressed={cycle === value}
      onClick={() => onChange(value)}
      className={`whitespace-nowrap rounded-full px-5 py-1.5 text-sm font-semibold transition-colors ${
        cycle === value ? 'segmented-active shadow' : 'text-secondary'
      }`}
    >
      {label}
    </button>
  );
  return (
    <div className="flex items-center gap-3">
      <div role="group" aria-label="Billing period" className="inline-flex rounded-full border border-primary bg-surface p-1">
        {option('monthly', 'Monthly')}
        {option('annual', 'Annual')}
      </div>
      {savings > 0 && <span className="badge-success whitespace-nowrap">Save up to {savings}%</span>}
    </div>
  );
}

// The custom properties that paint a plan in its colors; text falls back to whichever reads on the card.
const planColorVars = (plan: BillingPlan): CSSProperties => {
  const color = plan.color as string;
  const vars: Record<string, string> = { '--plan-color': color, '--plan-on-color': plan.color_text ?? readableTextOn(color) };
  if (plan.color_button) vars['--plan-button'] = plan.color_button;
  if (plan.color_button_text) vars['--plan-button-text'] = plan.color_button_text;
  return vars as CSSProperties;
};

function PlanCard({ plan, cycle, trialDays, name }: { plan: BillingPlan; cycle: Cycle; trialDays: number | null; name: UsageName }) {
  const annual = cycle === 'annual' ? annualPricing(plan) : null;
  const { amount, per } = planPriceParts(plan);
  const painted = plan.color !== null;
  const strong = painted ? '' : 'text-primary';
  const soft = painted ? 'opacity-80' : 'text-secondary';
  return (
    <div
      className={`plan-card rounded-2xl border border-primary bg-card p-2 shadow-lg ${plan.highlight ? 'plan-card-highlight' : ''}`}
      style={painted ? planColorVars(plan) : undefined}
    >
      {plan.highlight && <span className="plan-ribbon">{plan.highlight}</span>}
      <div className={`plan-card-head rounded-xl p-6 ${painted ? 'plan-accent' : 'bg-surface'}`}>
        <h2 className={`text-2xl font-bold ${strong}`}>{plan.name}</h2>
        <p className={`mt-1 text-sm ${soft}`}>{plan.description ?? ''}</p>
        <div className="mt-6 flex items-baseline gap-2 whitespace-nowrap">
          <span className={`text-4xl font-bold tracking-tight ${strong}`}>
            {annual ? formatPrice(annual.perMonthCents, plan.currency) : amount}
          </span>
          <span className={`text-sm font-medium ${soft}`}>{annual ? '/month' : per}</span>
        </div>
        <div className="mt-2 flex flex-wrap items-center gap-2 text-sm">
          {annual ? (
            <span className={`whitespace-nowrap ${soft}`}>
              <span className="line-through">{formatPrice(plan.price_cents * 12, plan.currency)}</span>{' '}
              {formatPrice(annual.annualCents, plan.currency)} billed yearly
            </span>
          ) : (
            hasTrial(plan, trialDays) && (
              <span
                className={`whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                  painted ? 'plan-accent-pill' : 'badge-info'
                }`}
              >
                {trialText(trialDays)}
              </span>
            )
          )}
        </div>
        <Link
          href={signupHref(plan, annual !== null)}
          className={`mt-6 inline-flex w-full items-center justify-center gap-2 whitespace-nowrap rounded-md px-4 py-3 font-semibold ${
            painted && plan.color_button ? 'plan-cta-accent' : 'btn-primary'
          }`}
        >
          <span>{ctaText(plan, trialDays)}</span>
          {annual && annual.savingsCents > 0 && (
            <span className="badge-success">Save {formatPrice(annual.savingsCents, plan.currency)}</span>
          )}
        </Link>
      </div>

      <div className="px-6 pb-6 pt-6">
        <p className="mb-4 text-xs font-semibold uppercase tracking-wide text-muted">Included in plan</p>
        <ul className="space-y-3">
          {planQuotaLines(plan, name).map((line) => (
            <li key={line} className="flex items-start gap-3 text-sm text-secondary">
              <Check className="h-5 w-5 flex-shrink-0 text-success" aria-hidden="true" />
              <span>{line}</span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

function CompareTable({
  plans,
  addons,
  cycle,
  trialDays,
  name,
}: {
  plans: BillingPlan[];
  addons: BillingPlan[];
  cycle: Cycle;
  trialDays: number | null;
  name: UsageName;
}) {
  const priceCell = (plan: BillingPlan) => {
    const annual = cycle === 'annual' ? annualPricing(plan) : null;
    if (annual) return `${formatPrice(annual.perMonthCents, plan.currency)} /month, billed yearly`;
    const { amount, per } = planPriceParts(plan);
    return `${amount} ${per}`;
  };
  return (
    <div className="table-container overflow-x-auto">
      <table className="w-full">
        <thead className="table-header">
          <tr>
            <th scope="col" className="table-header-cell text-left">Compare plans</th>
            {plans.map((plan) => (
              <th key={plan.id} scope="col" className="table-header-cell whitespace-nowrap text-center">
                {plan.color && (
                  <span
                    className="plan-color-dot mr-2 inline-block h-2.5 w-2.5 rounded-full"
                    style={planColorVars(plan)}
                    aria-hidden="true"
                  />
                )}
                {plan.name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="table-body">
          <tr className="table-row">
            <th scope="row" className="table-cell text-left font-medium text-primary">Price</th>
            {plans.map((plan) => (
              <td key={plan.id} className="table-cell whitespace-nowrap text-center">{priceCell(plan)}</td>
            ))}
          </tr>
          {QUOTA_NAMES.map((quota) => (
            <tr key={quota} className="table-row">
              <th scope="row" className="table-cell text-left font-medium text-primary">{quotaLabel(quota, name)}</th>
              {plans.map((plan) => (
                <td key={plan.id} className="table-cell whitespace-nowrap text-center">
                  {formatQuotaValue(quota, plan.quotas[quotaField(quota)])}
                </td>
              ))}
            </tr>
          ))}
          {trialDays !== null && trialDays > 0 && (
            <tr className="table-row">
              <th scope="row" className="table-cell text-left font-medium text-primary">Free trial</th>
              {plans.map((plan) => (
                <td key={plan.id} className="table-cell text-center">
                  {hasTrial(plan, trialDays) ? (
                    <span className="inline-flex items-center gap-1">
                      <Check className="h-4 w-4 text-success" aria-hidden="true" />
                      {trialDays} days
                    </span>
                  ) : (
                    <Minus className="mx-auto h-4 w-4 text-muted" aria-label="Not included" />
                  )}
                </td>
              ))}
            </tr>
          )}
          {addons.length > 0 && (
            <tr className="table-row">
              <th scope="colgroup" colSpan={plans.length + 1} className="table-cell text-left text-xs font-semibold uppercase tracking-wide text-muted">
                Add-on packs, on top of any plan
              </th>
            </tr>
          )}
          {addons.map((addon) => {
            const { amount, per } = planPriceParts(addon);
            return (
              <tr key={addon.id} className="table-row">
                <th scope="row" className="table-cell text-left font-medium text-primary">
                  {addon.name}
                  {planQuotaLines(addon, name).map((line) => (
                    <span key={line} className="block text-xs font-normal text-secondary">{line}</span>
                  ))}
                </th>
                {plans.map((plan) => (
                  <td key={plan.id} className="table-cell whitespace-nowrap text-center">{`${amount} ${per}`}</td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export default function PricingPage() {
  const [data, setData] = useState<PublicPlans | null>(null);
  const [loading, setLoading] = useState(true);
  const [cycle, setCycle] = useState<Cycle>('monthly');

  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const result = await getPublicPlans();
        if (active) setData(result);
      } catch {
        if (active) setData(null);
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const plans = signupPlans(data);
  const addons = data?.billing_enabled ? data.plans.filter((plan) => plan.kind === 'addon') : [];
  const trialDays = data?.trials_enabled ? data.trial_days : null;
  const savings = bestAnnualSavingsPercent(plans);
  const name = usageName(data);
  const anyAnnual = plans.some((plan) => annualPricing(plan) !== null);
  const bannerTitle = data?.banner_title?.trim();
  const bannerText = data?.banner_text?.trim();
  const { branding } = useBranding();

  return (
    <main className="flex min-h-screen flex-col bg-page" style={brandButtonVars(branding.primaryColor)}>
      <Navbar />

      <div className="container mx-auto flex-grow px-4 py-12">
        {(bannerTitle || bannerText) && (
          <section className="bg-hero-gradient mb-12 rounded-3xl px-8 py-10 text-white shadow-lg">
            <div className="flex items-start gap-4">
              <Sparkles className="mt-1 h-8 w-8 flex-shrink-0" aria-hidden="true" />
              <div>
                {bannerTitle && <h2 className="text-3xl font-extrabold tracking-tight md:text-4xl">{bannerTitle}</h2>}
                {bannerText && <p className="mt-3 max-w-3xl text-lg opacity-90">{bannerText}</p>}
              </div>
            </div>
          </section>
        )}

        <div className="mb-10 flex flex-col gap-6 md:flex-row md:items-end md:justify-between">
          <div>
            <h1 className="text-4xl font-bold tracking-tight text-primary md:text-5xl">Plans and pricing</h1>
            <p className="mt-3 text-lg text-secondary">
              {trialDays !== null && trialDays > 0
                ? `Paid plans start with a ${trialText(trialDays)}. Cancel anytime.`
                : 'Pick the plan that fits your team. Cancel anytime.'}
            </p>
          </div>
          {anyAnnual && <CycleToggle cycle={cycle} onChange={setCycle} savings={savings} />}
        </div>

        {loading ? (
          <div className="mx-auto max-w-md rounded-2xl bg-card p-8 shadow-lg">
            <LoadingState message="Loading plans..." />
          </div>
        ) : plans.length === 0 ? (
          <div className="mx-auto max-w-md rounded-2xl bg-card p-8 text-center shadow-lg">
            <h2 className="mb-2 text-xl font-semibold text-primary">Pricing is not available</h2>
            <p className="text-secondary">This deployment does not offer plans right now.</p>
          </div>
        ) : (
          <>
            <div className="plan-grid mx-auto max-w-7xl">
              {plans.map((plan) => (
                <PlanCard key={plan.id} plan={plan} cycle={cycle} trialDays={trialDays} name={name} />
              ))}
            </div>

            <div className="mt-10 flex flex-wrap justify-center gap-x-8 gap-y-2 text-sm text-muted">
              <span className="inline-flex items-center gap-2">
                <Lock className="h-4 w-4" aria-hidden="true" />
                Secure checkout with Stripe
              </span>
              <span className="inline-flex items-center gap-2">
                <CircleCheck className="h-4 w-4" aria-hidden="true" />
                Cancel anytime
              </span>
            </div>

            {(plans.length > 1 || addons.length > 0) && (
              <section className="mx-auto mt-20 max-w-6xl">
                <h2 className="mb-6 text-center text-2xl font-bold text-primary">Side by side</h2>
                <CompareTable plans={plans} addons={addons} cycle={cycle} trialDays={trialDays} name={name} />
              </section>
            )}
          </>
        )}
      </div>

      <Footer />
    </main>
  );
}
