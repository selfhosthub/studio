// ui/features/step-config/MappableParameterField/companions.ts

/** The parameter the width and height picker writes besides its own. */
export const RESOLUTION_HEIGHT_PARAMETER = 'height';

/** Parameters a parameter's widget writes besides its own. */
export function companionParameters(schema?: unknown): string[] {
  const widget = (schema as { ui?: { widget?: unknown } } | null | undefined)?.ui?.widget;
  return widget === 'resolution-picker' ? [RESOLUTION_HEIGHT_PARAMETER] : [];
}

/** The mappings after a parameter's mapping changes: its companions go onto the run form with it and come off with it. */
export function followOntoForm<M extends { mappingType?: string }>(
  mappings: Record<string, M>,
  companions: string[],
  mapping: M | null,
): Record<string, M> {
  if (companions.length === 0) return mappings;
  const next = { ...mappings };
  for (const companion of companions) {
    if (mapping?.mappingType === 'form') {
      next[companion] = { mappingType: 'form' } as M;
    } else if (next[companion]?.mappingType === 'form') {
      delete next[companion];
    }
  }
  return next;
}
