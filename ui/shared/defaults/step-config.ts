// ui/shared/defaults/step-config.ts

/**
 * Fresh-state defaults for step-configuration UI - what a user sees on
 * a never-touched step. Persisted preferences (serviceParametersExpanded
 * via localStorage; parameter_ui_state via the backend step.config) and
 * schema-driven ui_hints override these when present.
 *
 * See docs/plans/defaults-consolidation.md for the rationale.
 */
export interface StepConfigDefaults {
  /** Service-parameters section - expanded by default. */
  serviceParametersExpanded: boolean;
  /** Output-fields section - expanded by default. */
  outputFieldsExpanded: boolean;
  /** Output-fields viewer - schema tree by default (not raw JSON). */
  outputViewMode: 'schema' | 'json';
  /** Advanced-parameters sub-section - collapsed by default. */
  advancedParamsCollapsed: boolean;
  /**
   * Fallback files-per-iteration when neither num_images nor batch_size
   * is set on the step (or when the value coerces to NaN). Used when the
   * instance UI infers iteration grouping.
   */
  filesPerIteration: number;
  /** Async completion mode for a step that hasn't set one - synchronous polling. */
  completionMode: 'get' | 'webhook';
  /** Parameter-section title when the service declares no custom parameter_title. */
  parameterSectionTitle: string;
  /** Placeholder for an empty prompt variable field. */
  emptyPromptVariablePlaceholder: string;
  /** Placeholder for a tags field whose schema names none. */
  tagsPlaceholder: string;
  /** Width the size picker shows when the step holds none and the schema names none. */
  resolutionWidth: number;
  /** Height the size picker shows when the step holds none. */
  resolutionHeight: number;
  /** Placeholder for a link-or-file field whose schema names none. */
  fileLinkPlaceholder: string;
}

export const STEP_CONFIG_DEFAULTS: StepConfigDefaults = {
  serviceParametersExpanded: true,
  outputFieldsExpanded: true,
  outputViewMode: 'schema',
  advancedParamsCollapsed: true,
  filesPerIteration: 1,
  completionMode: 'get',
  parameterSectionTitle: 'Service Parameters',
  emptyPromptVariablePlaceholder: '(empty)',
  tagsPlaceholder: 'Type and press Enter to add',
  resolutionWidth: 1920,
  resolutionHeight: 1080,
  fileLinkPlaceholder: 'Enter URL or select file...',
};
