// ui/features/contact-messages/useUnreadContactMessages.ts

'use client';

import { useCallback } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { getUnreadContactMessageCount } from '@/shared/api';
import { TIMEOUTS } from '@/shared/lib/constants';

export const unreadContactMessagesKey = ['contact-messages', 'unread'] as const;

/** How many contact form messages no super admin has opened; zero until loaded or when disabled. */
export function useUnreadContactMessages(enabled: boolean): number {
  const { data } = useQuery({
    queryKey: unreadContactMessagesKey,
    queryFn: async () => (await getUnreadContactMessageCount()).unread,
    enabled,
    refetchInterval: TIMEOUTS.CONTACT_MESSAGES_POLL,
  });
  return enabled && data ? data : 0;
}

/** Marks the unread count stale so the nav badge refetches. */
export function useRefreshUnreadContactMessages() {
  const queryClient = useQueryClient();
  return useCallback(
    () => queryClient.invalidateQueries({ queryKey: unreadContactMessagesKey }),
    [queryClient]
  );
}
