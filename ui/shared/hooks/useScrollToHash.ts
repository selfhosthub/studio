// ui/shared/hooks/useScrollToHash.ts

import { useEffect } from 'react';
import { TIMEOUTS } from '@/shared/lib/constants';

// The element the address hash names, or null.
function hashTarget(): HTMLElement | null {
  const raw = window.location.hash.slice(1);
  if (!raw) return null;
  try {
    return document.getElementById(decodeURIComponent(raw));
  } catch {
    return document.getElementById(raw);
  }
}

/** Once ready, scrolls to the element the address hash names, waiting briefly for it to render; again on each hash change. */
export function useScrollToHash(ready: boolean): void {
  useEffect(() => {
    if (!ready) return;
    let observer: MutationObserver | null = null;
    let timer: number | undefined;
    const stop = () => {
      observer?.disconnect();
      observer = null;
      window.clearTimeout(timer);
    };
    const scroll = () => {
      stop();
      if (!window.location.hash) return;
      const target = hashTarget();
      if (target) {
        target.scrollIntoView({ block: 'start' });
        return;
      }
      observer = new MutationObserver(() => {
        const found = hashTarget();
        if (!found) return;
        stop();
        found.scrollIntoView({ block: 'start' });
      });
      observer.observe(document.body, { childList: true, subtree: true });
      timer = window.setTimeout(stop, TIMEOUTS.HASH_TARGET_WAIT);
    };
    const frame = window.requestAnimationFrame(scroll);
    window.addEventListener('hashchange', scroll);
    return () => {
      window.cancelAnimationFrame(frame);
      window.removeEventListener('hashchange', scroll);
      stop();
    };
  }, [ready]);
}
