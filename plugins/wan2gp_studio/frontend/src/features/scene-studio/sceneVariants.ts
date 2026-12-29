export type PromptVariantMode = "enhance" | "variation";

export interface PromptVariant {
  id: string;
  at: number;
  mode: PromptVariantMode;
  prompt: string;
}

export const MAX_PROMPT_VARIANTS = 4;

export function pushPromptVariant(
  variants: PromptVariant[],
  mode: PromptVariantMode,
  prompt: string,
): PromptVariant[] {
  const clean = prompt.trim();
  if (!clean) return variants;
  if (variants.length > 0 && variants[0].prompt.trim() === clean) return variants;
  const entry: PromptVariant = {
    id: `variant-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`,
    at: Date.now(),
    mode,
    prompt: clean,
  };
  return [entry, ...variants].slice(0, MAX_PROMPT_VARIANTS);
}

export function removePromptVariant(variants: PromptVariant[], id: string): PromptVariant[] {
  return variants.filter((variant) => variant.id !== id);
}
