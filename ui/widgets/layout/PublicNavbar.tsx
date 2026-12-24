// ui/widgets/layout/PublicNavbar.tsx

import Link from 'next/link';
import { serverFetch } from '@/shared/lib/page-visibility';
import { API_VERSION } from '@/shared/lib/config';
import DarkModeToggle from './DarkModeToggle';
import NavPageLinks from './NavPageLinks';
import { BrandLogo } from '@/shared/ui/BrandLogo';
import FloatingLogo from './FloatingLogo';
import { BAR_LOGO_HEIGHT } from './logoSizes';

const defaultPrimaryColor = '#3B82F6';

async function getBranding() {
  const response = await serverFetch(`${API_VERSION}/public/branding`, {
    next: { revalidate: 60, tags: ['branding'] },
  } as RequestInit);

  if (response) {
    return response.json();
  }
  return null;
}

async function getRegistrationSettings() {
  const response = await serverFetch(`${API_VERSION}/public/registration-settings`, {
    next: { revalidate: 60 },
  } as RequestInit);

  if (response) {
    const data = await response.json();
    return data.allow_registration ?? true;
  }
  return false;
}

export default async function PublicNavbar() {
  const [brandingData, allowRegistration] = await Promise.all([
    getBranding(),
    getRegistrationSettings(),
  ]);

  const shortName = brandingData?.short_name || '';
  const logoUrl = brandingData?.logo_url || null;
  const homeLogoHeight = Number(brandingData?.home_logo_height) || 0;
  const companyName = brandingData?.org_name || brandingData?.company_name || '';
  const primaryColor = brandingData?.primary_color || defaultPrimaryColor;

  return (
    <nav className="sticky top-0 z-10 shadow-sm bg-card text-primary">
      <div className="px-4 lg:container mx-auto">
        <div className="flex h-12 items-center justify-between">
          {/* Logo */}
          <div className="flex items-center">
            <Link href="/" className="flex items-center">
              {logoUrl && homeLogoHeight > BAR_LOGO_HEIGHT ? (
                <FloatingLogo src={logoUrl} alt={companyName || 'Logo'} height={homeLogoHeight} /> /* defaults-ok: alt text when the site has no name */
              ) : logoUrl ? (
                <BrandLogo
                  src={logoUrl}
                  alt={companyName || 'Logo'}
                  className="h-8 md:h-10 w-auto"
                />
              ) : shortName ? (
                <span className="text-xl font-bold md:text-2xl text-primary">
                  {shortName}
                </span>
              ) : null}
            </Link>
          </div>

          {/* Right side */}
          <div className="flex items-center space-x-2 md:space-x-4">
            <NavPageLinks />
            <DarkModeToggle colorClass="text-primary" />
            <Link
              href="/login"
              className="font-medium opacity-90 hover:opacity-100 transition-opacity text-primary"
            >
              Login
            </Link>
            {allowRegistration && (
              <Link
                href="/register"
                className="px-4 py-2 rounded-md font-medium transition-opacity hover:opacity-90"
                style={{
                  backgroundColor: primaryColor,
                  color: 'white',
                }}
              >
                Sign Up
              </Link>
            )}
          </div>
        </div>
      </div>
    </nav>
  );
}
