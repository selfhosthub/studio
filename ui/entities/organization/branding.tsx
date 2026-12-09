// ui/entities/organization/branding.tsx

// context/BrandingContext.tsx

'use client';

import React, { createContext, useContext, useState, useEffect, useCallback, ReactNode } from 'react';
import { useUser } from '@/entities/user';
import { getOrganization, getPublicBranding } from '@/shared/api';
import { useApiStatus } from '@/shared/hooks/useApiStatus';
import { resolveUploadUrl } from '@/shared/lib/config';

const DEFAULT_FAVICON = '/favicon.ico';

/** Point every icon link in the head at the branding favicon, or back at the default. */
export function applyFavicon(faviconUrl: string | null | undefined): void {
  const href = resolveUploadUrl(faviconUrl) || DEFAULT_FAVICON;
  const links = document.querySelectorAll<HTMLLinkElement>("link[rel~='icon']");
  if (links.length === 0) {
    const link = document.createElement('link');
    link.rel = 'icon';
    link.href = href;
    document.head.appendChild(link);
    return;
  }
  links.forEach((link) => {
    link.href = href;
  });
}

export interface BrandingConfig {
  companyName: string;
  shortName: string;
  logoUrl: string | null;
  faviconUrl?: string | null;
  primaryColor: string;
  secondaryColor: string;
  accentColor: string;
  tagline?: string;
  // Marketing page colors
  heroGradientStart?: string;
  heroGradientEnd?: string;
  headerBackground?: string;
  headerText?: string;
  sectionBackground?: string;
}

interface BrandingContextType {
  branding: BrandingConfig;
  isLoading: boolean;
  refreshBranding: () => Promise<void>;
}

// Empty defaults - no fallback text, only structural defaults for colors
const defaultBranding: BrandingConfig = {
  companyName: '',
  shortName: '',
  logoUrl: null,
  primaryColor: '#3B82F6', // blue-600
  secondaryColor: '#10B981', // green-500
  accentColor: '#F59E0B', // amber-500
  tagline: undefined,
  // Marketing page colors
  heroGradientStart: '#2563EB', // blue-600
  heroGradientEnd: '#4F46E5', // indigo-600
  headerBackground: '#FFFFFF', // white
  headerText: '#3B82F6', // blue-600
  sectionBackground: '#F9FAFB' // gray-50
};

const BrandingContext = createContext<BrandingContextType | undefined>(undefined);

interface BrandingProviderProps {
  children: ReactNode;
}

export const BrandingProvider: React.FC<BrandingProviderProps> = ({ children }) => {
  const apiStatus = useApiStatus();
  const [branding, setBranding] = useState<BrandingConfig>(defaultBranding);
  const [isLoading, setIsLoading] = useState(true);
  const userContext = useUser();

  const loadBranding = useCallback(async () => {
    try {
      // Site branding (the system org's) is the base for everyone
      let brandingData: BrandingConfig = defaultBranding;
      try {
        const data = await getPublicBranding();
        // Public API returns org_name (organization.name) and company_name (settings.branding.company_name)
        brandingData = {
          companyName: data.org_name || data.company_name || '',
          shortName: data.short_name || '',
          logoUrl: data.logo_url || null,
          faviconUrl: data.favicon_url || null,
          primaryColor: data.primary_color || defaultBranding.primaryColor,
          secondaryColor: data.secondary_color || defaultBranding.secondaryColor,
          accentColor: data.accent_color || defaultBranding.accentColor,
          tagline: data.tagline || undefined,
          heroGradientStart: data.hero_gradient_start || defaultBranding.heroGradientStart,
          heroGradientEnd: data.hero_gradient_end || defaultBranding.heroGradientEnd,
          headerBackground: data.header_background || defaultBranding.headerBackground,
          headerText: data.header_text || defaultBranding.headerText,
          sectionBackground: data.section_background || defaultBranding.sectionBackground
        };
      } catch {
        // Public API unavailable - use defaults
      }

      // A logged-in user's org overrides each field it has set; the rest stay the site's
      if (userContext?.user?.org_id) {
        try {
          const org = await getOrganization(userContext.user.org_id);
          const orgBranding = org.settings?.branding;
          const site = brandingData;
          brandingData = {
            companyName: org.name || orgBranding?.company_name || site.companyName,
            shortName: orgBranding?.short_name || site.shortName,
            logoUrl: orgBranding?.logo_url || site.logoUrl,
            faviconUrl: orgBranding?.favicon_url || site.faviconUrl,
            primaryColor: orgBranding?.primary_color || site.primaryColor,
            secondaryColor: orgBranding?.secondary_color || site.secondaryColor,
            accentColor: orgBranding?.accent_color || site.accentColor,
            tagline: orgBranding?.tagline || site.tagline,
            heroGradientStart: orgBranding?.hero_gradient_start || site.heroGradientStart,
            heroGradientEnd: orgBranding?.hero_gradient_end || site.heroGradientEnd,
            headerBackground: orgBranding?.header_background || site.headerBackground,
            headerText: orgBranding?.header_text || site.headerText,
            sectionBackground: orgBranding?.section_background || site.sectionBackground
          };
        } catch {
          // Org unavailable - keep the site's branding
        }
      }

      setBranding(brandingData);
      injectCSSVariables(brandingData);
    } finally {
      setIsLoading(false);
    }
  }, [userContext?.user?.org_id]);

  const injectCSSVariables = (_config: BrandingConfig) => {
    // Branding colors are no longer injected into global CSS variables.
    // Dashboard UI uses fixed semantic colors from NEXT_PUBLIC_DASHBOARD_* env vars
    // (injected via dashboardColorScript in layout.tsx).
    // Marketing components consume branding via the useBranding() hook directly.
  };

  const refreshBranding = async () => {
    setIsLoading(true);
    await loadBranding();
  };

  useEffect(() => {
    if (apiStatus !== 'up') return;
    // Load branding once API is confirmed reachable:
    // - If user is authenticated: load from their organization
    // - If unauthenticated: load based on domain (public API)
    loadBranding();
  }, [apiStatus, loadBranding]);

  useEffect(() => {
    applyFavicon(branding.faviconUrl);
  }, [branding.faviconUrl]);

  return (
    <BrandingContext.Provider value={{ branding, isLoading, refreshBranding }}>
      {children}
    </BrandingContext.Provider>
  );
};

export const useBranding = (): BrandingContextType => {
  const context = useContext(BrandingContext);
  if (context === undefined) {
    throw new Error('useBranding must be used within a BrandingProvider');
  }
  return context;
};
