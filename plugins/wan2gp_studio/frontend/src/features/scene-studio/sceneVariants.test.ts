import { describe, expect, it } from "vitest";
import { MAX_PROMPT_VARIANTS, pushPromptVariant, removePromptVariant } from "./sceneVariants";

describe("scene prompt variants", () => {
  it("prepends variants, trims text and ignores empty or duplicate results", () => {
    const first = pushPromptVariant([], "enhance", "  Enhanced prompt  ");
    expect(first).toHaveLength(1);
    expect(first[0]).toMatchObject({ mode: "enhance", prompt: "Enhanced prompt" });
    expect(pushPromptVariant(first, "variation", "   ")).toBe(first);
    expect(pushPromptVariant(first, "variation", "Enhanced prompt")).toBe(first);

    const second = pushPromptVariant(first, "variation", "Alternative take");
    expect(second.map((variant) => variant.prompt)).toEqual(["Alternative take", "Enhanced prompt"]);
    expect(second[0].mode).toBe("variation");
  });

  it("caps stored variants and removes one by id", () => {
    let variants = pushPromptVariant([], "enhance", "Start");
    for (let index = 0; index < MAX_PROMPT_VARIANTS + 2; index += 1) {
      variants = pushPromptVariant(variants, "variation", `Variant ${index}`);
    }
    expect(variants).toHaveLength(MAX_PROMPT_VARIANTS);
    expect(variants[0].prompt).toBe(`Variant ${MAX_PROMPT_VARIANTS + 1}`);
    const removed = removePromptVariant(variants, variants[1].id);
    expect(removed).toHaveLength(MAX_PROMPT_VARIANTS - 1);
    expect(removed.some((variant) => variant.id === variants[1].id)).toBe(false);
  });
});
