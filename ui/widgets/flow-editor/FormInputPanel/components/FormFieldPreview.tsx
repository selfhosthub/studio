// ui/widgets/flow-editor/FormInputPanel/components/FormFieldPreview.tsx

'use client';

import React from 'react';
import { FormField, FormFieldConfig } from '@/entities/workflow';
import { FormFieldRenderer, schemaPropsFor } from '@/features/form-field-renderer';

interface FormFieldPreviewProps {
  field: FormField;
  config: FormFieldConfig;
  value: unknown;
  error?: string;
  onChange: (stepId: string, paramKey: string, value: unknown) => void;
  /** Every preview value, keyed `{step_id}.{parameter_key}`. */
  formValues?: Record<string, unknown>;
  /** The whole form, so a widget that writes a second parameter finds its field. */
  fields?: FormField[];
}

/**
 * Author-facing preview of the runtime form field, shown in the flow
 * editor's FormInputPanel. Delegates to the shared FormFieldRenderer so
 * the preview never drifts from what end users actually see when the
 * workflow runs. The wrapper exists only to adapt the caller's
 * `(stepId, paramKey, value)` onChange signature to the renderer's
 * single-argument one.
 */
export function FormFieldPreview({
  field,
  config,
  value,
  error,
  onChange,
  formValues = {},
  fields,
}: FormFieldPreviewProps) {
  const paramKey = `${field.step_id}.${field.parameter_key}`;
  return (
    <FormFieldRenderer
      config={config}
      value={value}
      onChange={(next) => onChange(field.step_id, field.parameter_key, next)}
      onSiblingChange={(parameterKey, next) => onChange(field.step_id, parameterKey, next)}
      error={error}
      paramKey={paramKey}
      {...schemaPropsFor(field, formValues, fields)}
    />
  );
}
