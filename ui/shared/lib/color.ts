// ui/shared/lib/color.ts

import type { CSSProperties } from 'react';

const DARK_TEXT = '#111827';
const LIGHT_TEXT = '#ffffff';
const LIGHT_BACKGROUND_LUMINANCE = 0.179;

// WCAG relative luminance of a #rrggbb color.
function luminance(hex: string): number {
  const value = hex.replace('#', '');
  const channel = (i: number) => {
    const c = parseInt(value.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * channel(0) + 0.7152 * channel(2) + 0.0722 * channel(4);
}

// Dark or light text, whichever has more contrast on the given #rrggbb background.
export function readableTextOn(hex: string): string {
  return luminance(hex) > LIGHT_BACKGROUND_LUMINANCE ? DARK_TEXT : LIGHT_TEXT;
}

// WCAG contrast ratio between two #rrggbb colors, from 1 to 21.
export function contrastRatio(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

// The WCAG AA contrast ratio for normal text.
export const READABLE_CONTRAST = 4.5;

// The WCAG contrast ratio for bold button labels and other user interface parts.
export const BUTTON_CONTRAST = 3;

// White button text when it reaches the button contrast, dark text on light colors.
export function buttonTextOn(hex: string): string {
  return contrastRatio(hex, LIGHT_TEXT) >= BUTTON_CONTRAST ? LIGHT_TEXT : DARK_TEXT;
}

export const HEX_COLOR = /^#[0-9a-fA-F]{6}$/;

// Points the site's primary button at the brand color, with text that reads on it.
export const brandButtonVars = (brand: string | undefined): CSSProperties | undefined =>
  brand && HEX_COLOR.test(brand)
    ? ({
        '--theme-btn-primary-bg': brand,
        '--theme-btn-primary-border': brand,
        '--theme-btn-primary-text': buttonTextOn(brand),
        '--theme-btn-primary-hover': `color-mix(in srgb, ${brand} 85%, #000000)`,
      } as CSSProperties)
    : undefined;

// A white button for a brand-colored banner, its text in the brand color when that reads on white.
export const heroButtonVars = (brand: string | undefined): CSSProperties => {
  const text = brand && HEX_COLOR.test(brand) && contrastRatio(brand, LIGHT_TEXT) >= READABLE_CONTRAST ? brand : DARK_TEXT;
  return {
    '--theme-btn-primary-bg': LIGHT_TEXT,
    '--theme-btn-primary-border': LIGHT_TEXT,
    '--theme-btn-primary-text': text,
    '--theme-btn-primary-hover': `color-mix(in srgb, ${LIGHT_TEXT} 90%, ${text})`,
  } as CSSProperties;
};

// Primary button colors for public pages: the chosen colors, else the brand color with readable text.
export const pageButtonVars = (
  brand: string | undefined,
  color?: string | null,
  textColor?: string | null
): CSSProperties | undefined => {
  const bg = color && HEX_COLOR.test(color) ? color : brand;
  const vars = brandButtonVars(bg);
  if (!vars || !textColor || !HEX_COLOR.test(textColor)) return vars;
  return { ...vars, '--theme-btn-primary-text': textColor } as CSSProperties;
};
