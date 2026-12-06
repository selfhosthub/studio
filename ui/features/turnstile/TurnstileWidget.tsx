// ui/features/turnstile/TurnstileWidget.tsx

'use client';

import { useEffect, useRef, useState } from 'react';
import Script from 'next/script';

interface TurnstileApi {
  render: (element: HTMLElement, options: Record<string, unknown>) => string;
  reset: (widgetId?: string) => void;
  remove: (widgetId: string) => void;
}

declare global {
  interface Window {
    turnstile?: TurnstileApi;
  }
}

const SCRIPT_URL = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';

interface TurnstileWidgetProps {
  siteKey: string;
  onToken: (token: string | null) => void;
  /** Change it to get a fresh check, after a submit spent the last token. */
  resetKey?: number;
}

/** Cloudflare Turnstile's check; hands its token up and clears it when the check expires or errors. */
export function TurnstileWidget({ siteKey, onToken, resetKey = 0 }: TurnstileWidgetProps) {
  const container = useRef<HTMLDivElement>(null);
  const widgetId = useRef<string | null>(null);
  const latestOnToken = useRef(onToken);
  const [ready, setReady] = useState(() => typeof window !== 'undefined' && Boolean(window.turnstile));

  useEffect(() => {
    latestOnToken.current = onToken;
  }, [onToken]);

  useEffect(() => {
    if (!ready || !container.current || !window.turnstile) return;
    widgetId.current = window.turnstile.render(container.current, {
      sitekey: siteKey,
      callback: (token: string) => latestOnToken.current(token),
      'expired-callback': () => latestOnToken.current(null),
      'error-callback': () => latestOnToken.current(null),
    });
    return () => {
      if (widgetId.current) window.turnstile?.remove(widgetId.current);
      widgetId.current = null;
    };
  }, [ready, siteKey]);

  useEffect(() => {
    if (!resetKey || !widgetId.current) return;
    window.turnstile?.reset(widgetId.current);
    latestOnToken.current(null);
  }, [resetKey]);

  return (
    <>
      <Script src={SCRIPT_URL} strategy="afterInteractive" onReady={() => setReady(true)} />
      <div ref={container} className="my-4" data-testid="turnstile" />
    </>
  );
}
