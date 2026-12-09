// ui/app/(authenticated)/files/lib/siteAssets.ts

export interface SiteAssetUrls {
  logoUrl?: string | null;
  faviconUrl?: string | null;
}

/** 'site logo' or 'site favicon' when branding points at this file's public link, else null. */
export function siteAssetRole(fileId: string, urls: SiteAssetUrls): string | null {
  const link = `/public/media/${fileId}`;
  if (urls.logoUrl?.endsWith(link)) return 'site logo';
  if (urls.faviconUrl?.endsWith(link)) return 'site favicon';
  return null;
}
