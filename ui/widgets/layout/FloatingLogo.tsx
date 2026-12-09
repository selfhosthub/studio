// ui/widgets/layout/FloatingLogo.tsx

'use client';

import { useEffect, useState, type CSSProperties } from 'react';
import { BrandLogo } from '@/shared/ui/BrandLogo';
import { BAR_LOGO_HEIGHT, MOBILE_SCALE } from './logoSizes';


interface FloatingLogoProps {
  src: string;
  alt: string;
  height: number;
}

/** Home page logo at its set height, overhanging the bar; shrinks to bar size once the page scrolls past it. */
export default function FloatingLogo({ src, alt, height }: FloatingLogoProps) {
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > height);
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, [height]);

  const mobileHeight = Math.max(BAR_LOGO_HEIGHT, Math.round(height * MOBILE_SCALE));

  const style = {
    '--logo-h': `${height}px`,
    '--logo-h-sm': `${mobileHeight}px`,
  } as CSSProperties;

  return (
    <div className="relative h-8 md:h-10 w-[160px] md:w-[240px]" style={style} data-testid="floating-logo">
      <BrandLogo
        src={src}
        alt={alt}
        className={`absolute top-0 left-0 w-auto object-contain object-left transition-[height] duration-200 ${
          scrolled
            ? 'h-8 md:h-10 max-w-[160px] md:max-w-[240px]'
            : 'h-[var(--logo-h-sm)] md:h-[var(--logo-h)] max-w-[60vw] md:max-w-[480px]'
        }`}
      />
    </div>
  );
}
