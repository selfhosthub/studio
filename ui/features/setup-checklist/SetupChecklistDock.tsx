// ui/features/setup-checklist/SetupChecklistDock.tsx

'use client';

import { useCallback, useEffect, useState, type CSSProperties } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { CheckCircle2, ChevronRight, ListChecks, MinusCircle, X } from 'lucide-react';
import { useUser } from '@/entities/user';
import { getSetupChecklist, updateSetupChecklist, type SetupChecklist, type SetupItemKey } from '@/shared/api';
import { useConfirm } from '@/shared/ui/ConfirmDialog';

// Remembers, in this browser only, that the panel was folded into its tab
const MINIMIZED_KEY = 'setup-checklist-minimized';

// The help menu sends this to open the checklist, hidden or finished
const OPEN_EVENT = 'setup-checklist:open';

/** Opens the setup checklist panel from anywhere, such as the help menu. */
export function openSetupChecklist(): void {
  window.dispatchEvent(new Event(OPEN_EVENT));
}

const REFRESH_EVENT = 'setup-checklist:refresh';

// Asks the checklist to re-read its steps after a setting it tracks was saved.
export function refreshSetupChecklist(): void {
  window.dispatchEvent(new Event(REFRESH_EVENT));
}

// What each item asks for and where it is done
const ITEMS: Record<SetupItemKey, { title: string; help: string; action: string; href: string; guide: string; skipLabel?: string }> = {
  public_addresses: {
    title: 'Public addresses',
    help: 'The site and API addresses people reach, set in the server environment.',
    action: 'How to set them',
    href: '/docs/super-admin#step-1-public-addresses',
    guide: '/docs/super-admin#step-1-public-addresses',
  },
  email: {
    title: 'Email',
    help: 'Connect a mail provider and send yourself a test email.',
    action: 'Open Email settings',
    href: '/settings/email',
    guide: '/docs/super-admin#step-2-email',
    skipLabel: 'Run without email',
  },
  bot_protection: {
    title: 'Bot protection',
    help: 'Add Cloudflare Turnstile to sign-up, password reset and contact.',
    action: 'Open Bot protection',
    href: '/settings/email#bot-protection',
    guide: '/docs/super-admin#step-3-bot-protection',
    skipLabel: 'Skip',
  },
  billing: {
    title: 'Billing',
    help: 'Connect Stripe, switch billing on and enable a paid plan.',
    action: 'Open Billing settings',
    href: '/settings/billing?section=settings',
    guide: '/docs/super-admin#step-4-billing',
    skipLabel: 'Not charging',
  },
  signups: {
    title: 'Sign-ups',
    help: 'Decide whether visitors can create their own accounts.',
    action: 'Open Billing settings',
    href: '/settings/billing?section=settings#allow-signups',
    guide: '/docs/super-admin#step-5-sign-ups',
  },
};

// The share of steps finished, read by .setup-dock-fill
function progressVars(finished: number, total: number): CSSProperties {
  return { '--setup-dock-progress': `${(finished / total) * 100}%` } as CSSProperties;
}

// Starts as the edge tab; the page narrows only while someone has the panel open
function readMinimized(): boolean {
  if (typeof window === 'undefined') return true;
  try {
    return window.localStorage.getItem(MINIMIZED_KEY) !== '0';
  } catch {
    return true;
  }
}

function writeMinimized(value: boolean): void {
  try {
    window.localStorage.setItem(MINIMIZED_KEY, value ? '1' : '0');
  } catch {
    // Storage blocked; the panel just opens again next visit
  }
}

/** A super admin's setup checklist: a tab on the right edge that opens into a docked panel; it follows them across pages and ticks as they work. */
export function SetupChecklistDock() {
  const { user } = useUser();
  const pathname = usePathname();
  const isSuperAdmin = user?.role === 'super_admin';
  const [checklist, setChecklist] = useState<SetupChecklist | null>(null);
  const [minimized, setMinimized] = useState(readMinimized);
  const [entered, setEntered] = useState(false);
  // Shown on request even when hidden or every step is done
  const confirm = useConfirm();

  // Reads the checklist again on every page change, so a finished step ticks right away.
  const load = useCallback(async () => {
    try {
      setChecklist(await getSetupChecklist());
    } catch {
      setChecklist(null);
    }
  }, []);

  useEffect(() => {
    if (!isSuperAdmin) return;
    void (async () => {
      await load();
    })();
  }, [isSuperAdmin, pathname, load]);

  useEffect(() => {
    if (!isSuperAdmin) return;
    const refresh = () => void load();
    window.addEventListener(REFRESH_EVENT, refresh);
    return () => window.removeEventListener(REFRESH_EVENT, refresh);
  }, [isSuperAdmin, load]);

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => setEntered(true));
    return () => window.cancelAnimationFrame(frame);
  }, []);

  // Opens on the help menu's request, bringing back a hidden checklist
  useEffect(() => {
    if (!isSuperAdmin) return;
    const open = () => {
      setMinimized(false);
      writeMinimized(false);
      void (async () => {
        try {
          const current = await getSetupChecklist();
          setChecklist(current.hidden ? await updateSetupChecklist({ hidden: false }) : current);
        } catch {
          setChecklist(null);
        }
      })();
    };
    window.addEventListener(OPEN_EVENT, open);
    return () => window.removeEventListener(OPEN_EVENT, open);
  }, [isSuperAdmin]);

  const visible = Boolean(isSuperAdmin && checklist && !checklist.hidden);


  // Makes room for the panel or its tab, so the page narrows beside it instead of sitting under it.
  useEffect(() => {
    if (!visible) return;
    const name = minimized ? 'has-setup-dock-tab' : 'has-setup-dock-open';
    document.body.classList.add(name);
    return () => document.body.classList.remove(name);
  }, [visible, minimized]);

  const fold = (value: boolean) => {
    setMinimized(value);
    writeMinimized(value);
  };

  // Saves a skip, an unskip or hide, and shows the checklist the server returns.
  const update = async (change: Parameters<typeof updateSetupChecklist>[0]) => {
    setChecklist(await updateSetupChecklist(change));
  };

  // Hides the checklist for good, asking first unless every step is done.
  const hide = async () => {
    if (checklist?.complete) {
      await update({ hidden: true });
      return;
    }
    const ok = await confirm({
      title: 'Hide the setup checklist?',
      message: 'You can open it again from the help menu, the question mark at the top of the page.',
      confirmLabel: 'Hide',
    });
    if (ok) {
      await update({ hidden: true });
    }
  };

  if (!visible || !checklist) return null;
  const left = checklist.items.filter((i) => !i.done && !i.skipped).length;
  const total = checklist.items.length;
  const finished = total - left;
  const shown = `transition-all duration-300 ease-out ${entered ? 'translate-x-0 opacity-100' : 'translate-x-6 opacity-0'}`;

  if (minimized) {
    return (
      <button
        type="button"
        onClick={() => fold(false)}
        className={`setup-dock-tab fixed right-0 top-1/2 z-40 flex -translate-y-1/2 flex-col items-center gap-2 rounded-l-xl px-2 py-4 text-xs font-semibold ${shown}`}
        aria-label={checklist.complete ? 'Setup complete' : `Finish setting up, ${left} left`}
      >
        <ListChecks className="h-4 w-4" />
        <span className="[writing-mode:vertical-rl] rotate-180 tracking-wide">{checklist.complete ? 'All set' : 'Finish setting up'}</span>
        <span className="rounded-full bg-white/25 px-1.5 py-0.5">{finished}/{total}</span>
      </button>
    );
  }

  return (
    <aside
      role="complementary"
      aria-labelledby="setup-checklist-title"
      className={`setup-dock bg-card fixed right-4 top-1/2 z-40 w-[calc(100vw-2rem)] max-w-sm -translate-y-1/2 overflow-hidden rounded-2xl ${shown}`}
    >
      <div className="setup-dock-header px-5 pb-4 pt-4">
        <div className="flex items-start justify-between gap-2">
          <div className="flex items-center gap-2">
            <ListChecks className="h-5 w-5" />
            <h2 id="setup-checklist-title" className="text-base font-semibold">{checklist.complete ? 'All set' : 'Finish setting up'}</h2>
          </div>
          <div className="flex gap-1">
            <button type="button" className="rounded-md p-1 hover:bg-white/15" onClick={() => fold(true)} aria-label="Minimize">
              <ChevronRight className="h-4 w-4" />
            </button>
            <button type="button" className="rounded-md p-1 hover:bg-white/15" onClick={() => void hide()} aria-label={checklist.complete ? 'Close' : 'Hide for good'}>
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>
        <p className="mt-1 text-sm text-white/85">
          {checklist.complete
            ? 'Every step is done. Close this when you are ready; the help menu opens it again.'
            : `${finished} of ${total} done. ${left} ${left === 1 ? 'step' : 'steps'} left.`}
        </p>
        <div className="setup-dock-track mt-3 h-1.5 w-full overflow-hidden rounded-full">
          <div className="setup-dock-fill h-full rounded-full" style={progressVars(finished, total)} />
        </div>
      </div>
      <ol className="space-y-1 p-3">
        {checklist.items.map((item, index) => {
          const meta = ITEMS[item.key];
          const open = !item.done && !item.skipped;
          return (
            <li key={item.key} className={`flex items-start gap-3 rounded-xl px-3 py-2.5 ${open ? 'setup-dock-step-open' : ''}`}>
              {item.done ? (
                <CheckCircle2 className="mt-0.5 h-5 w-5 flex-shrink-0 text-success" aria-label="Done" />
              ) : item.skipped ? (
                <MinusCircle className="mt-0.5 h-5 w-5 flex-shrink-0 text-muted" aria-label="Skipped" />
              ) : (
                <span className="setup-dock-number mt-0.5 flex h-5 w-5 flex-shrink-0 items-center justify-center rounded-full text-[11px] font-bold" aria-label="To do">
                  {index + 1}
                </span>
              )}
              <div className="min-w-0 flex-1">
                <p className={`text-sm font-medium ${open ? 'text-primary' : 'text-muted line-through decoration-1'}`}>{meta.title}</p>
                {open && <p className="mt-0.5 text-xs text-muted">{meta.help}</p>}
                {item.skipped && <p className="text-xs text-muted">Skipped</p>}
                {!item.done && (
                  <div className="mt-2 flex flex-wrap items-center gap-3 text-xs">
                    {open && (
                      <Link href={meta.href} className="setup-dock-action rounded-full px-3 py-1 font-medium">
                        {meta.action}
                      </Link>
                    )}
                    {open && meta.guide !== meta.href && (
                      <Link href={meta.guide} className="link">
                        How to set this up
                      </Link>
                    )}
                    {item.skippable && open && (
                      <button type="button" className="link" onClick={() => void update({ skip: item.key })}>
                        {meta.skipLabel}
                      </button>
                    )}
                    {item.skipped && (
                      <button type="button" className="link" onClick={() => void update({ unskip: item.key })}>
                        Undo
                      </button>
                    )}
                  </div>
                )}
              </div>
            </li>
          );
        })}
      </ol>
      <div className="border-t border-primary px-5 py-3 text-xs">
        <Link href="/docs/super-admin#setup-checklist" className="link">Step by step guide</Link>
      </div>
    </aside>
  );
}
