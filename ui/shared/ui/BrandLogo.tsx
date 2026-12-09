// ui/shared/ui/BrandLogo.tsx

'use client';

import { useSyncExternalStore } from 'react';
import { resolveUploadUrl } from '@/shared/lib/config';

interface BrandLogoProps {
  src: string;
  alt: string;
  className?: string;
}

const subscribe = () => () => {};

/** The branding logo, resolved against the API origin in the browser, where the runtime API URL is known. */
export function BrandLogo({ src, alt, className }: BrandLogoProps) {
  const resolved = useSyncExternalStore(
    subscribe,
    () => resolveUploadUrl(src),
    () => undefined,
  );

  if (!resolved) {
    return null;
  }

  // eslint-disable-next-line @next/next/no-img-element -- logo served from the API origin, not Next image domains
  return <img src={resolved} alt={alt} className={className} />;
}
