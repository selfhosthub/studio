// ui/app/(authenticated)/settings/billing/components/PlanColorsField.tsx

'use client';

import type { CSSProperties } from 'react';
import { PLAN_COLOR_PRESETS, type PlanCardColors } from '@/shared/defaults';
import { READABLE_CONTRAST, contrastRatio } from '@/features/billing';

type ColorKey = keyof PlanCardColors;

const CARD_FIELDS: { key: ColorKey; label: string }[] = [
  { key: 'color', label: 'Card' },
  { key: 'color_text', label: 'Text' },
];
const BUTTON_FIELDS: { key: ColorKey; label: string }[] = [
  { key: 'color_button', label: 'Button' },
  { key: 'color_button_text', label: 'Button text' },
];
const FIELDS = [...CARD_FIELDS, ...BUTTON_FIELDS];

// The custom properties that paint a card sample in the given colors.
export const planCardVars = (c: PlanCardColors): CSSProperties =>
  ({
    '--plan-color': c.color,
    '--plan-on-color': c.color_text,
    '--plan-button': c.color_button,
    '--plan-button-text': c.color_button_text,
  }) as CSSProperties;

const same = (a: PlanCardColors, b: PlanCardColors) => FIELDS.every(({ key }) => a[key] === b[key]);

interface PlanColorsFieldProps {
  value: PlanCardColors;
  onChange: (value: PlanCardColors) => void;
}

export function PlanColorsField({ value, onChange }: PlanColorsFieldProps) {
  const siteButton = value.color_button === '';
  const buttonClass = siteButton ? 'btn-primary' : 'plan-cta-accent';
  const hardToRead = [
    contrastRatio(value.color, value.color_text) < READABLE_CONTRAST && 'the text on the card',
    !siteButton && contrastRatio(value.color_button, value.color_button_text) < READABLE_CONTRAST && 'the button text',
  ].filter(Boolean);
  const picker = ({ key, label }: { key: ColorKey; label: string }) => (
    <label key={key} className="flex items-center gap-2 text-sm text-primary">
      <input
        type="color"
        aria-label={`${label} color`}
        className="h-8 w-10 cursor-pointer rounded border border-primary bg-input"
        value={value[key]}
        onChange={(e) => onChange({ ...value, [key]: e.target.value })}
      />
      {label}
    </label>
  );
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2" role="group" aria-label="Color presets">
        {PLAN_COLOR_PRESETS.map((preset) => (
          <button
            key={preset.name}
            type="button"
            aria-pressed={same(value, preset)}
            onClick={() => onChange({ color: preset.color, color_text: preset.color_text, color_button: preset.color_button, color_button_text: preset.color_button_text })}
            className={`plan-accent flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-semibold ${
              same(value, preset) ? 'ring-2 ring-offset-2' : ''
            }`}
            style={planCardVars(preset)}
          >
            {preset.name}
            <span className="plan-cta-accent rounded px-1.5 py-0.5">Go</span>
          </button>
        ))}
      </div>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {CARD_FIELDS.map(picker)}
        {!siteButton && BUTTON_FIELDS.map(picker)}
      </div>
      <label className="flex items-center gap-2 text-sm text-primary">
        <input
          type="checkbox"
          className="form-checkbox"
          aria-label="Use the site's button"
          checked={siteButton}
          onChange={(e) =>
            onChange(
              e.target.checked
                ? { ...value, color_button: '', color_button_text: '' }
                : { ...value, color_button: '#ffffff', color_button_text: value.color }
            )
          }
        />
        Use the site&apos;s button
        <span className="btn-primary pointer-events-none rounded px-2 py-0.5 text-xs" aria-hidden="true">
          Button
        </span>
      </label>
      {hardToRead.length > 0 && (
        <p className="text-sm text-warning" role="status">
          Hard to read: {hardToRead.join(' and ')}. Pick colors further apart.
        </p>
      )}
      <div className="plan-accent rounded-xl p-4" style={planCardVars(value)} data-testid="plan-colors-preview">
        <p className="font-bold">Plan name</p>
        <p className="text-sm opacity-80">How the card reads on the pricing page.</p>
        <span className={`${buttonClass} mt-3 inline-block rounded-md px-4 py-2 text-sm font-semibold`}>Get started</span>
      </div>
    </div>
  );
}
