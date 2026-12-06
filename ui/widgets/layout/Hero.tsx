// ui/widgets/layout/Hero.tsx

'use client';

import { useBranding } from '@/entities/organization';
import { useHomeSiteContent } from '@/entities/site-content';
import { useRegistrationSettings } from '@/entities/registration';
import { PageHero } from './PageHero';

const Hero = () => {
  const { branding } = useBranding();
  const { hero, isLoading: contentLoading } = useHomeSiteContent();
  const { allowRegistration } = useRegistrationSettings();

  if (contentLoading || hero.visible === false) return null;

  // An empty link means no button; an unset link falls back to sign-up, or login when sign-up is off.
  const ctaHref = hero.cta_link === '' ? null : hero.cta_link || (allowRegistration ? '/register' : '/login');
  const ctaText = hero.cta_text || (allowRegistration ? 'Get Started' : 'Sign In');
  const headline = hero.headline || branding.companyName || 'Your AI Workflow Platform';
  const subtext = hero.subtext || branding.tagline || 'Build, run, and manage automated workflows.';

  return <PageHero headline={headline} subtext={subtext} ctaText={ctaText} ctaHref={ctaHref} />;
};

export default Hero;
