// ui/features/step-config/MappableParameterField/components/StaticInputRenderer.tsx

'use client';

import React from 'react';
import { Step } from '@/entities/workflow';
import { STEP_CONFIG_DEFAULTS } from '@/shared/defaults';
import DynamicCombobox from '@/shared/ui/DynamicCombobox';
import { getArrayWidget } from '@/shared/lib/array-widget-registry';
import '@/features/step-config/register-builtin-widgets';
import { DateTimePickerModal } from './DateTimePickerModal';
import { ResolutionPicker } from './ResolutionPicker';
import { RESOLUTION_HEIGHT_PARAMETER } from '../companions';
import { FieldInput, type FieldInputSize } from './FieldInput';
import type { PropertySchema } from '../types';

/** The widget that draws an array parameter by itself; null when the items panel draws it. */
export function standaloneArrayWidget(schema: PropertySchema, providerId?: string): string | null {
  if (schema.type !== 'array') return null;
  if (schema.dynamicOptions && providerId) return 'dynamic-combobox';
  const name = schema.ui?.widget || (schema.items?.enum ? 'multiselect' : null);
  return name && getArrayWidget(name) ? name : null;
}

interface StaticInputRendererProps {
  schema: PropertySchema;
  value: any;
  paramKey: string;
  label: string;
  onValueChange: (key: string, value: any) => void;
  allFieldValues?: Record<string, any>;
  exampleValue?: any;
  providerId?: string;
  credentialId?: string;
  required?: boolean;
  previousSteps: Step[];
  /** Key-value keys holding a stored secret the viewer cannot read. */
  configuredKeys?: string[];
  size?: FieldInputSize;
  autoFocus?: boolean;
  /** DOM id for a provider-fetched picker; defaults to paramKey. */
  inputId?: string;
}

export function StaticInputRenderer({
  schema,
  value,
  paramKey,
  label,
  onValueChange,
  allFieldValues,
  exampleValue,
  providerId,
  credentialId,
  required = false,
  previousSteps,
  configuredKeys,
  size = 'default',
  autoFocus,
  inputId,
}: StaticInputRendererProps) {
  const handleChange = (next: any) => onValueChange(paramKey, next);
  const comboboxSize = size === 'form' ? 'form' : 'compact';

  const arrayWidget = standaloneArrayWidget(schema, providerId);
  if (arrayWidget) {
    if (schema.dynamicOptions && providerId) {
      return (
        <DynamicCombobox
          id={inputId ?? paramKey}
          value={Array.isArray(value) ? value : (schema.default || [])}
          onChange={handleChange}
          dynamicOptions={schema.dynamicOptions}
          providerId={providerId}
          credentialId={credentialId}
          formData={allFieldValues || {}}
          required={required}
          placeholder={schema.ui?.placeholder || `Select ${schema.title || paramKey}...`}
          className="flex-1"
          multiple={true}
          previousSteps={previousSteps}
          size={comboboxSize}
        />
      );
    }
    // The registry hands back a stable component, so it is drawn with createElement.
    const widget = getArrayWidget(arrayWidget)!;
    const commonProps = {
      value: Array.isArray(value) ? value : (schema.default || []),
      paramKey,
    };
    if (arrayWidget === 'tags') {
      return React.createElement(widget, {
        ...commonProps,
        itemType: schema.items?.type || 'string', // defaults-ok: item type when the schema names none
        placeholder: schema.ui?.placeholder || STEP_CONFIG_DEFAULTS.tagsPlaceholder,
        onChange: onValueChange,
      });
    }
    if (arrayWidget === 'record-editor') {
      return (
        <div className="flex-1 w-full">
          {React.createElement(widget, {
            ...commonProps,
            onChange: handleChange,
            providerId,
            credentialId,
            fieldValues: allFieldValues,
            config: schema.ui?.schemaConfig,
            previousSteps,
          })}
        </div>
      );
    }
    if (arrayWidget === 'multiselect') {
      return React.createElement(widget, { value, schema, paramKey, onValueChange });
    }
    return React.createElement(widget, { ...commonProps, schema, onValueChange });
  }

  if (schema.ui?.widget === 'resolution-picker') {
    return (
      <ResolutionPicker
        width={value ?? schema.default ?? STEP_CONFIG_DEFAULTS.resolutionWidth}
        height={allFieldValues?.[RESOLUTION_HEIGHT_PARAMETER] ?? STEP_CONFIG_DEFAULTS.resolutionHeight}
        onWidthChange={(w) => onValueChange(paramKey, w)}
        onHeightChange={(h) => onValueChange(RESOLUTION_HEIGHT_PARAMETER, h)}
        minValue={schema.minimum}
        maxValue={schema.maximum}
      />
    );
  }

  if (schema.format === 'date' || schema.format === 'date-time') {
    return (
      <DateTimePickerModal
        value={value ?? schema.default ?? ''}
        onChange={handleChange}
        format={schema.format}
        placeholder={schema.ui?.placeholder}
      />
    );
  }

  if (schema.dynamicOptions && providerId) {
    const placeholderText = exampleValue !== undefined
      ? `e.g. ${typeof exampleValue === 'string' ? exampleValue : JSON.stringify(exampleValue)}`
      : schema.ui?.placeholder || `Select or enter ${schema.title || paramKey}...`;
    return (
      <DynamicCombobox
        id={inputId ?? paramKey}
        value={value ?? ''}
        onChange={handleChange}
        dynamicOptions={schema.dynamicOptions}
        providerId={providerId}
        credentialId={credentialId}
        formData={allFieldValues || {}}
        required={required}
        placeholder={placeholderText}
        className="flex-1"
        previousSteps={previousSteps}
        size={comboboxSize}
      />
    );
  }

  return (
    <FieldInput
      schema={schema}
      value={value}
      onChange={handleChange}
      size={size}
      paramKey={paramKey}
      label={label}
      required={required}
      configuredKeys={configuredKeys}
      autoFocus={autoFocus}
    />
  );
}
