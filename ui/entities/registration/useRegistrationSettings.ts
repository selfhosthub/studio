// ui/entities/registration/useRegistrationSettings.ts

'use client';

import { useState, useEffect } from 'react';
import { useApiStatus } from '@/shared/hooks/useApiStatus';
import { getPublicRegistrationSettings } from '@/shared/api';

interface RegistrationSettings {
  allowRegistration: boolean;
  emailEnabled: boolean;
  turnstileSiteKey: string | null;
}

export function useRegistrationSettings() {
  const apiStatus = useApiStatus();
  const [settings, setSettings] = useState<RegistrationSettings>({ allowRegistration: false, emailEnabled: false, turnstileSiteKey: null });
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    if (apiStatus !== 'up') return;

    const fetchSettings = async () => {
      try {
        const data = await getPublicRegistrationSettings();
        setSettings({
          allowRegistration: data.allow_registration ?? true,
          emailEnabled: data.email_enabled === true,
          turnstileSiteKey: data.turnstile_site_key ?? null,
        });
      } catch {
        // Silently fail - API may be unreachable
      } finally {
        setIsLoading(false);
      }
    };
    fetchSettings();
  }, [apiStatus]);

  return { ...settings, isLoading };
}
