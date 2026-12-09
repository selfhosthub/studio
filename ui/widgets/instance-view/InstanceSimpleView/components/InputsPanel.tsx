// ui/widgets/instance-view/InstanceSimpleView/components/InputsPanel.tsx

"use client";

import React, { useState } from "react";
import { Loader2 } from "lucide-react";
import { FormField } from "@/entities/workflow";
import {
  FormFieldRenderer,
  companionFieldKeys,
  schemaPropsFor,
  collectMissingRequiredFields,
  collectPatternViolations,
  type RequiredCheckEntry,
  type PatternCheckEntry,
  type PatternViolation,
} from "@/features/form-field-renderer";
import { JsonTreeView } from "./JsonTreeView";
import { normalizeConfig, extractDisplayValues } from "../utils";
import { InstanceSimpleViewProps } from "../types";

interface InputsPanelProps {
  instance: InstanceSimpleViewProps["instance"];
  formSchema: InstanceSimpleViewProps["formSchema"];
  formValues: Record<string, unknown>;
  setFormValues: React.Dispatch<React.SetStateAction<Record<string, unknown>>>;
  onFormSubmit: InstanceSimpleViewProps["onFormSubmit"];
  isSubmittingForm: boolean;
  /** False hides Submit & Start from a user who neither owns the run nor administers it. */
  canControlRun?: boolean;
}

export function InputsPanel({
  instance,
  formSchema,
  formValues,
  setFormValues,
  onFormSubmit,
  isSubmittingForm,
  canControlRun = true,
}: InputsPanelProps) {
  const [missingFields, setMissingFields] = useState<string[]>([]);
  const [invalidFields, setInvalidFields] = useState<PatternViolation[]>([]);

  const fields = formSchema?.fields || [];
  const companionKeys = companionFieldKeys(fields);

  // The value a field holds before any edit: the run's saved input, else the field's default.
  const savedValueOf = (field: FormField): unknown => {
    const key = `${field.step_id}.${field.parameter_key}`;
    return (
      instance.input_data?.form_values?.[key] ??
      instance.input_data?.[key] ??
      instance.input_data?.[field.parameter_key] ??
      normalizeConfig(field.config).defaultValue ??
      ""
    );
  };

  // Current values of the fields another field's widget draws, keyed like formValues.
  const companionValues: Record<string, unknown> = {};
  for (const field of fields) {
    const key = `${field.step_id}.${field.parameter_key}`;
    if (companionKeys.has(key)) {
      companionValues[key] = formValues[key] !== undefined ? formValues[key] : savedValueOf(field);
    }
  }

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();

    const finalValues: Record<string, unknown> = {};
    const entries: RequiredCheckEntry[] = [];
    const patternEntries: PatternCheckEntry[] = [];

    for (const field of fields) {
      const cfg = normalizeConfig(field.config);
      const key = `${field.step_id}.${field.parameter_key}`;
      const saved = savedValueOf(field);
      if (saved !== "") finalValues[key] = saved;

      const typed = formValues[key];
      const effective = typed !== undefined ? typed : saved;
      entries.push({
        label: cfg.label || field.parameter_key,
        required: !!cfg.required,
        value: effective,
      });
      patternEntries.push({
        label: cfg.label || field.parameter_key,
        pattern: cfg.pattern,
        value: effective,
      });
    }

    const missing = collectMissingRequiredFields(entries);
    if (missing.length > 0) {
      setMissingFields(missing);
      return;
    }
    setMissingFields([]);
    const invalid = collectPatternViolations(patternEntries);
    if (invalid.length > 0) {
      setInvalidFields(invalid);
      return;
    }
    setInvalidFields([]);
    onFormSubmit({ ...finalValues, ...formValues });
  };

  const handleChange = (formValueKey: string, newValue: unknown) => {
    setFormValues((prev) => ({ ...prev, [formValueKey]: newValue }));
    if (missingFields.length > 0) setMissingFields([]);
    if (invalidFields.length > 0) setInvalidFields([]);
  };

  return (
    <div className="p-4 space-y-4">
      <div className="bg-card rounded-lg border border-primary p-4">
        <h3 className="text-lg font-medium text-primary mb-4">Input Parameters</h3>

        {fields.length > 0 ? (
          <form onSubmit={handleSubmit} className="space-y-4" noValidate>
            {fields.map((field: FormField) => {
              const config = normalizeConfig(field.config);
              const formValueKey = `${field.step_id}.${field.parameter_key}`;
              if (companionKeys.has(formValueKey)) return null;
              const value =
                formValues[formValueKey] !== undefined ? formValues[formValueKey] : savedValueOf(field);

              return (
                <div key={formValueKey}>
                  <label className="block text-sm font-medium text-secondary mb-1">
                    {config.label}
                    {config.required && <span className="text-danger ml-1">*</span>}
                  </label>
                  {config.description && (
                    <p className="text-xs text-secondary mb-1">{config.description}</p>
                  )}
                  <FormFieldRenderer
                    config={config}
                    value={value}
                    onChange={(next) => handleChange(formValueKey, next)}
                    onSiblingChange={(parameterKey, next) =>
                      handleChange(`${field.step_id}.${parameterKey}`, next)
                    }
                    paramKey={formValueKey}
                    {...schemaPropsFor(field, { ...companionValues, ...formValues }, fields)}
                  />
                </div>
              );
            })}

            {missingFields.length > 0 && (
              <div className="alert alert-error" role="alert">
                <p className="text-sm text-danger">
                  Please fill in required field
                  {missingFields.length > 1 ? "s" : ""}: {missingFields.join(", ")}
                </p>
              </div>
            )}

            {invalidFields.length > 0 && (
              <div className="alert alert-error" role="alert">
                <p className="text-sm text-danger">
                  Invalid format: {invalidFields
                    .map((f) => `${f.label} (expected pattern: ${f.pattern})`)
                    .join(", ")}
                </p>
              </div>
            )}

            {canControlRun && (
            <button
              type="submit"
              disabled={isSubmittingForm}
              className="btn-primary w-full mt-4 py-2.5 flex items-center justify-center gap-2"
            >
              {isSubmittingForm ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Submitting...
                </>
              ) : (
                "Submit & Start"
              )}
            </button>
            )}
          </form>
        ) : instance.input_data && Object.keys(instance.input_data).length > 0 ? (
          <div className="space-y-3">
            {extractDisplayValues(instance.input_data).map(({ key, label, value }) => (
              <div key={key}>
                <label className="block text-sm font-medium text-secondary mb-1">{label}</label>
                <div className="px-3 py-2 bg-surface rounded-md border border-primary text-sm text-primary">
                  {typeof value === "object"
                    ? JSON.stringify(value, null, 2)
                    : String(value ?? "\u2014")}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm text-secondary italic">No inputs provided</p>
        )}
      </div>

      <JsonTreeView
        id="inputs-raw"
        title="Raw Input Data"
        data={instance.input_data}
        fallbackText="No input data"
      />
    </div>
  );
}
