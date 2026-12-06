// ui/app/(authenticated)/settings/site/components/PageButtonsField.tsx

'use client';

import { useBranding } from '@/entities/organization';
import { BUTTON_CONTRAST, buttonTextOn, contrastRatio, pageButtonVars } from '@/shared/lib/color';
import type { PageButtonColors } from '../types';

const FALLBACK_BRAND = '#3b82f6';

interface PageButtonsFieldProps {
  value: PageButtonColors;
  onChange: (value: PageButtonColors) => void;
}

// Colors for the buttons in page text, defaulting to the brand color.
export function PageButtonsField({ value, onChange }: PageButtonsFieldProps) {
  const { branding } = useBranding();
  const brand = branding.primaryColor || FALLBACK_BRAND;
  const custom = value.button_color !== null;
  const bg = value.button_color ?? brand;
  const fg = value.button_text_color ?? buttonTextOn(bg);
  const hardToRead = contrastRatio(bg, fg) < BUTTON_CONTRAST;

  const picker = (label: string, color: string, key: keyof PageButtonColors) => (
    <input
      type="color"
      aria-label={label}
      title={label}
      className="h-7 w-8 cursor-pointer rounded border border-primary bg-input"
      value={color}
      onChange={(e) => onChange({ ...value, [key]: e.target.value })}
    />
  );

  return (
    <section className="flex flex-wrap items-center gap-3 rounded-lg border border-primary px-4 py-3">
      <span className="text-sm font-semibold text-primary">Button colors</span>
      <label className="flex items-center gap-2 text-sm text-primary">
        <input
          type="checkbox"
          className="form-checkbox"
          checked={custom}
          onChange={(e) =>
            onChange(
              e.target.checked
                ? { button_color: bg, button_text_color: buttonTextOn(bg) }
                : { button_color: null, button_text_color: null }
            )
          }
        />
        Use my own button colors
      </label>
      {custom && (
        <>
          {picker('Button color', bg, 'button_color')}
          {picker('Button text color', fg, 'button_text_color')}
        </>
      )}
      <span style={pageButtonVars(brand, value.button_color, value.button_text_color)}>
        <span className="btn-primary pointer-events-none px-3 py-1 text-sm font-semibold">Sample</span>
      </span>
      {hardToRead ? (
        <span className="text-sm text-warning" role="status">Hard to read: pick colors further apart.</span>
      ) : (
        <span className="text-sm text-muted">{custom ? 'Buttons in page text. Banner buttons stay white.' : 'Brand color on buttons in page text. Banner buttons stay white.'}</span>
      )}
    </section>
  );
}
