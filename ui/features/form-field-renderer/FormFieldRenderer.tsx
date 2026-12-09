// ui/features/form-field-renderer/FormFieldRenderer.tsx

'use client';

import React from 'react';
import type { FormFieldConfig, FormFieldType } from '@/entities/workflow';
import { TextField } from './fields/TextField';
import { TextareaField } from './fields/TextareaField';
import { NumberField } from './fields/NumberField';
import { SelectField } from './fields/SelectField';
import { ComboboxField } from './fields/ComboboxField';
import { MultiselectField } from './fields/MultiselectField';
import { CheckboxField } from './fields/CheckboxField';
import { FileField } from './fields/FileField';
import { DateField } from './fields/DateField';
import { DatetimeField } from './fields/DatetimeField';
import { JsonField } from './fields/JsonField';
import { TagsField } from './fields/TagsField';
import { KeyValueField } from './fields/KeyValueField';
import {
  StaticInputRenderer,
  standaloneArrayWidget,
} from '@/features/step-config/MappableParameterField/components/StaticInputRenderer';
import type { PropertySchema } from '@/features/step-config/MappableParameterField/types';
import { companionParameters } from '@/features/step-config/MappableParameterField/companions';

/** What a field's step supplies to the node editor renderer. */
export interface FormFieldContext {
  /** The parameter's key as its service names it. */
  parameterKey: string;
  /** The step's provider and credential, for options fetched from the provider. */
  providerId?: string | null;
  credentialId?: string | null;
  /** The step's values, by parameter key, that fetched options or a companion-writing widget read. */
  values?: Record<string, unknown>;
  /** The parameters this field's widget also writes that have a field on the form. */
  companions?: string[];
}

/** The parts of a server form field the node editor renderer draws from. */
export interface SchemaFormField {
  step_id: string;
  parameter_key: string;
  parameter_schema?: Record<string, unknown> | null;
  provider_id?: string | null;
  credential_id?: string | null;
  context_values?: Record<string, unknown> | null;
}

/** The companions of a field's widget that have their own field on the form. */
function companionsOnForm(field: SchemaFormField, fields: SchemaFormField[]): string[] {
  return companionParameters(field.parameter_schema).filter((companion) =>
    fields.some((other) => other.step_id === field.step_id && other.parameter_key === companion)
  );
}

/** Form keys (`{step_id}.{parameter_key}`) of the fields another field's widget draws and writes. */
export function companionFieldKeys(fields: SchemaFormField[]): Set<string> {
  const keys = new Set<string>();
  for (const field of fields) {
    for (const companion of companionsOnForm(field, fields)) keys.add(`${field.step_id}.${companion}`);
  }
  return keys;
}

/** Renderer props for a server form field; formValues is keyed `{step_id}.{parameter_key}`, fields is the whole form. */
export function schemaPropsFor(
  field: SchemaFormField,
  formValues: Record<string, unknown>,
  fields?: SchemaFormField[]
): { schema: PropertySchema | null; context: FormFieldContext } {
  const companions = fields ? companionsOnForm(field, fields) : undefined;
  let values: Record<string, unknown> | undefined;
  if (field.provider_id || companions?.length) {
    const prefix = `${field.step_id}.`;
    values = { ...field.context_values };
    for (const [key, value] of Object.entries(formValues)) {
      if (key.startsWith(prefix)) values[key.slice(prefix.length)] = value;
    }
  }
  return {
    schema: (field.parameter_schema ?? null) as PropertySchema | null,
    context: {
      parameterKey: field.parameter_key,
      providerId: field.provider_id ?? undefined,
      credentialId: field.credential_id ?? undefined,
      values,
      companions,
    },
  };
}

// Array widgets the node editor renderer draws without a step around it.
const STANDALONE_ARRAY_WIDGETS = ['tags', 'multiselect', 'dynamic-combobox'];

/** True when the node editor renderer can draw this parameter outside the editor; companions are those on the form. */
export function drawsFromSchema(
  schema: PropertySchema,
  providerId?: string | null,
  companions?: string[]
): boolean {
  if (schema.type === 'array') {
    const widget = standaloneArrayWidget(schema, providerId ?? undefined);
    return widget !== null && STANDALONE_ARRAY_WIDGETS.includes(widget);
  }
  // A widget that writes a second parameter needs a form field to write it to.
  return companionParameters(schema).every((companion) => companions?.includes(companion));
}

export interface FormFieldRendererProps {
  /** Canonical (camelCase) config. Entry points normalize before calling. */
  config: FormFieldConfig;
  /** Current field value. Shape varies by fieldType. */
  value: unknown;
  /** Emits the new value. Entry points adapt to their own keying model. */
  onChange: (next: unknown) => void;
  /** Optional validation error; subcomponents apply error styling when set. */
  error?: string;
  /** Focus this field on mount - used by the first field in PreRunForm. */
  autoFocus?: boolean;
  /**
   * Stable param key for widgets that need one (TagsInput, MultiselectInput
   * use it as a state discriminator). Optional - subcomponents fall back to
   * an empty string when not supplied.
   */
  paramKey?: string;
  /** The service's definition of the parameter; with it the node editor renderer draws the field. */
  schema?: PropertySchema | null;
  /** The field's step context, used with `schema`. */
  context?: FormFieldContext;
  /** Emits a value the field's widget writes to another parameter of its step. */
  onSiblingChange?: (parameterKey: string, next: unknown) => void;
}

/**
 * Canonical form-field renderer. A field that carries its parameter `schema` is drawn by
 * the node editor's renderer, so both places show the same widget. Any other field goes
 * through the switch over `FormFieldType`, where every union member routes to a dedicated
 * subcomponent. No caller should switch on `fieldType` directly.
 */
export function FormFieldRenderer({
  config,
  value,
  onChange,
  error,
  autoFocus,
  paramKey,
  schema,
  context,
  onSiblingChange,
}: FormFieldRendererProps) {
  if (schema && drawsFromSchema(schema, context?.providerId, context?.companions)) {
    const parameterKey = context?.parameterKey ?? paramKey ?? '';
    // The form's placeholder shows in place of the definition's.
    const drawnSchema = config.placeholder
      ? { ...schema, ui: { ...schema.ui, placeholder: config.placeholder } }
      : schema;
    return (
      <div className={error ? 'border border-danger rounded' : undefined}>
        <StaticInputRenderer
          schema={drawnSchema}
          value={value}
          paramKey={parameterKey}
          inputId={paramKey}
          label={config.label}
          onValueChange={(key, next) => {
            if (key === parameterKey) onChange(next);
            else onSiblingChange?.(key, next);
          }}
          allFieldValues={context?.values}
          providerId={context?.providerId ?? undefined}
          credentialId={context?.credentialId ?? undefined}
          required={config.required}
          previousSteps={[]}
          size="form"
          autoFocus={autoFocus}
        />
      </div>
    );
  }

  const fieldType = config.fieldType as FormFieldType | undefined;

  switch (fieldType) {
    case 'textarea':
      return <TextareaField config={config} value={value} onChange={onChange} error={error} autoFocus={autoFocus} />;
    case 'number':
      return <NumberField config={config} value={value} onChange={onChange} error={error} autoFocus={autoFocus} />;
    case 'select':
      return <SelectField config={config} value={value} onChange={onChange} error={error} />;
    case 'combobox':
      return <ComboboxField config={config} value={value} onChange={onChange} error={error} autoFocus={autoFocus} paramKey={paramKey} />;
    case 'multiselect':
      return <MultiselectField config={config} value={value} onChange={onChange} paramKey={paramKey} />;
    case 'checkbox':
      return <CheckboxField config={config} value={value} onChange={onChange} />;
    case 'file':
      return <FileField config={config} value={value} onChange={onChange} error={error} />;
    case 'date':
      return <DateField config={config} value={value} onChange={onChange} error={error} />;
    case 'datetime':
      return <DatetimeField config={config} value={value} onChange={onChange} error={error} />;
    case 'json':
      return <JsonField config={config} value={value} onChange={onChange} error={error} />;
    case 'tags':
      return <TagsField config={config} value={value} onChange={onChange} paramKey={paramKey} />;
    case 'key-value':
      return <KeyValueField config={config} value={value} onChange={onChange} />;
    case 'text':
    default:
      return <TextField config={config} value={value} onChange={onChange} error={error} autoFocus={autoFocus} />;
  }
}
