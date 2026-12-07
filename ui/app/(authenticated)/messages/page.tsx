// ui/app/(authenticated)/messages/page.tsx

'use client';

import { useCallback, useEffect, useState } from 'react';
import { ChevronDown, ChevronRight, Inbox } from 'lucide-react';
import { EmptyState, ErrorState, LoadingState, Pagination, useConfirm } from '@/shared/ui';
import { useRoleAccess } from '@/features/roles';
import { errorMessage } from '@/features/billing/format';
import { useToast } from '@/features/toast';
import { useRefreshUnreadContactMessages } from '@/features/contact-messages';
import { formatDate } from '@/shared/lib/dateFormatter';
import { DEFAULT_PAGE_SIZE, PAGE_SIZE_OPTIONS } from '@/shared/lib/pagination';
import {
  deleteContactMessage,
  listContactMessages,
  markContactMessageRead,
  type ContactMessagePage,
  type ContactMessage,
} from '@/shared/api';

export default function MessagesPage() {
  const { hasAccess, isLoading: accessLoading } = useRoleAccess(['super_admin']);
  const { toast } = useToast();
  const confirm = useConfirm();
  const refreshUnread = useRefreshUnreadContactMessages();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(DEFAULT_PAGE_SIZE);
  const [data, setData] = useState<ContactMessagePage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);

  // Loads one page of messages, newest first.
  const load = useCallback(async (nextPage: number, size: number) => {
    setError(null);
    try {
      setData(await listContactMessages((nextPage - 1) * size, size));
    } catch (err) {
      setError(errorMessage(err));
    }
  }, []);

  useEffect(() => {
    if (!hasAccess) return;
    void (async () => {
      await load(page, pageSize);
    })();
  }, [hasAccess, load, page, pageSize]);

  // Opens or closes a message; opening an unread one marks it read.
  const toggle = async (message: ContactMessage) => {
    if (openId === message.id) {
      setOpenId(null);
      return;
    }
    setOpenId(message.id);
    if (message.read_at) return;
    try {
      const read = await markContactMessageRead(message.id);
      setData((prev) => prev && { ...prev, items: prev.items.map((m) => (m.id === read.id ? read : m)) });
      void refreshUnread();
    } catch (err) {
      toast({ title: `Could not mark the message read: ${errorMessage(err)}`, variant: 'destructive' });
    }
  };

  // Deletes a message after confirmation and reloads the page it was on.
  const remove = async (message: ContactMessage) => {
    const ok = await confirm({
      title: 'Delete message',
      message: `Delete the message from ${message.name}? This cannot be undone.`,
      confirmLabel: 'Delete',
      variant: 'danger',
    });
    if (!ok) return;
    try {
      await deleteContactMessage(message.id);
      toast({ title: 'Message deleted', variant: 'success' });
      void refreshUnread();
      const lastOnPage = data?.items.length === 1 && page > 1;
      if (lastOnPage) setPage(page - 1);
      else await load(page, pageSize);
    } catch (err) {
      toast({ title: `Could not delete the message: ${errorMessage(err)}`, variant: 'destructive' });
    }
  };

  if (accessLoading) return <LoadingState message="Loading messages..." />;
  if (!hasAccess) return null;

  const total = data ? data.total : 0;
  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <div className="px-4 py-6 sm:px-6 lg:px-8">
      <div className="mb-8">
        <h1 className="text-2xl font-semibold text-primary">Messages</h1>
        <p className="mt-2 section-subtitle">
          Messages sent through the public contact form, newest first. Opening a message marks it read.
        </p>
      </div>

      {error && <ErrorState message={error} onRetry={() => void load(page, pageSize)} />}
      {!error && !data && <LoadingState message="Loading messages..." />}
      {!error && data && data.items.length === 0 && (
        <EmptyState
          icon={<Inbox size={32} />}
          title="No messages yet"
          description="Messages sent through the public contact form appear here."
        />
      )}
      {!error && data && data.items.length > 0 && (
        <div className="bg-card shadow overflow-hidden sm:rounded-md">
          <div className="border-b border-primary bg-card px-4 py-4 sm:px-6">
            <Pagination
              currentPage={page}
              totalPages={totalPages}
              totalCount={total}
              pageSize={pageSize}
              onPageChange={setPage}
              onPageSizeChange={(size) => {
                setPageSize(size);
                setPage(1);
              }}
              pageSizeOptions={PAGE_SIZE_OPTIONS}
              itemLabel="message"
              position="top"
            />
          </div>
          <ul className="divide-y divide-primary">
            {data.items.map((m) => {
              const isOpen = openId === m.id;
              return (
                <li key={m.id} data-testid="contact-message" className={m.read_at ? '' : 'bg-info-subtle'}>
                  <div className="px-4 py-4 sm:px-6">
                    <button
                      type="button"
                      aria-expanded={isOpen}
                      onClick={() => void toggle(m)}
                      className="w-full flex items-start justify-between gap-4 text-left"
                    >
                      <span className="flex items-start gap-2 min-w-0">
                        {isOpen ? <ChevronDown size={16} className="mt-0.5 shrink-0" /> : <ChevronRight size={16} className="mt-0.5 shrink-0" />}
                        <span className="min-w-0">
                          <span className={`block text-sm text-primary wrap-anywhere ${m.read_at ? '' : 'font-semibold'}`}>{m.subject}</span>
                          <span className="block text-sm text-muted wrap-anywhere">
                            {m.name} &lt;{m.email}&gt;{m.company ? `, ${m.company}` : ''}
                          </span>
                        </span>
                      </span>
                      <span className="shrink-0 text-sm text-muted">
                        {m.created_at ? formatDate(m.created_at) : ''}
                        {!m.read_at && <span className="ml-2 badge badge-info">New</span>}
                      </span>
                    </button>
                    {isOpen && (
                      <div className="mt-3 ml-6 space-y-3">
                        <p className="text-sm text-primary whitespace-pre-wrap wrap-anywhere">{m.message}</p>
                        <div className="flex items-center gap-4 text-sm">
                          <a className="link" href={`mailto:${encodeURIComponent(m.email)}?subject=${encodeURIComponent(`Re: ${m.subject}`)}`}>
                            Reply by email
                          </a>
                          <button type="button" className="text-danger hover:underline" onClick={() => void remove(m)}>
                            Delete
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </div>
  );
}
