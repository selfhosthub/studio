// ui/features/form-field-renderer/fields/FileField.tsx

'use client';

import React from 'react';
import { UserFilePicker } from '@/features/files';
import type { FormFieldConfig } from '@/entities/workflow';

interface Props {
  config: FormFieldConfig;
  value: unknown;
  onChange: (next: string) => void;
  error?: string;
}

type MediaType = 'all' | 'image' | 'video' | 'audio';

// Picker filter from the first accepted MIME pattern, e.g. image/* -> image.
function mediaTypeFrom(accepted: string[] | undefined | null): MediaType {
  const media = accepted?.[0]?.split('/')[0];
  return media === 'image' || media === 'video' || media === 'audio' ? media : 'all';
}

export function FileField({ config, value, onChange, error }: Props) {
  return (
    <div className={error ? 'border border-danger rounded' : undefined}>
      <UserFilePicker
        value={typeof value === 'string' ? value : ''}
        onChange={onChange}
        mediaTypeFilter={mediaTypeFrom(config.acceptedFileTypes)}
        placeholder={config.placeholder || undefined}
      />
    </div>
  );
}
