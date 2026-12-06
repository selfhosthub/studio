// ui/shared/defaults/billing.ts

/**
 * Fresh-state defaults for the super-admin plan form: what a new plan or pack starts as.
 */
export interface BillingPlanFormDefaults {
  kind: 'plan' | 'addon';
  price: string;
  currency: string;
  interval: 'monthly' | 'yearly' | 'one_time';
  isActive: boolean;
  isDefault: boolean;
  sortOrder: string;
}

export const BILLING_PLAN_FORM_DEFAULTS: BillingPlanFormDefaults = {
  kind: 'plan',
  price: '0',
  currency: 'usd',
  interval: 'monthly',
  isActive: true,
  isDefault: false,
  sortOrder: '0',
};

export interface PlanCardColors {
  color: string;
  color_text: string;
  color_button: string;
  color_button_text: string;
}

export interface PlanColorPreset extends PlanCardColors {
  name: string;
}

/**
 * Ready-made plan card colors: a strong card color, text that reads on it, and a button that stands out.
 */
export const PLAN_COLOR_PRESETS: PlanColorPreset[] = [
  { name: 'Indigo', color: '#4f46e5', color_text: '#ffffff', color_button: '#ffffff', color_button_text: '#4338ca' },
  { name: 'Violet', color: '#7c3aed', color_text: '#ffffff', color_button: '#ffffff', color_button_text: '#6d28d9' },
  { name: 'Rose', color: '#e11d74', color_text: '#ffffff', color_button: '#ffffff', color_button_text: '#be185d' },
  { name: 'Emerald', color: '#047857', color_text: '#ffffff', color_button: '#ffffff', color_button_text: '#065f46' },
  { name: 'Sky', color: '#0369a1', color_text: '#ffffff', color_button: '#ffffff', color_button_text: '#075985' },
  { name: 'Lime', color: '#bef264', color_text: '#1a2e05', color_button: '#ffffff', color_button_text: '#3f6212' },
  { name: 'Amber', color: '#fbbf24', color_text: '#1c1003', color_button: '#ffffff', color_button_text: '#92400e' },
  { name: 'Midnight', color: '#0f172a', color_text: '#ffffff', color_button: '#4f46e5', color_button_text: '#ffffff' },
];
