import { useEffect, useState, type RefObject } from "react";
import { formatCount } from "../../utils/format";

export interface PromptCardProps {
  promptRef?: RefObject<HTMLTextAreaElement | null>;
  prompt: string;
  negativePrompt: string;
  promptLimit: number;
  onPromptChange: (value: string) => void;
  onNegativeChange: (value: string) => void;
  onToast: (message: string, isError?: boolean) => void;
  onOpenSceneStudio?: () => void;
}

async function copyTextFallback(text: string): Promise<boolean> {
  if (typeof navigator !== "undefined" && navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      // Fall through to execCommand (non-HTTPS LAN origins).
    }
  }
  if (typeof document === "undefined") return false;
  const temp = document.createElement("textarea");
  temp.value = text;
  temp.style.position = "fixed";
  temp.style.opacity = "0";
  document.body.appendChild(temp);
  temp.select();
  let ok = false;
  try {
    ok = document.execCommand("copy");
  } catch {
    ok = false;
  } finally {
    temp.remove();
  }
  return ok;
}

export function PromptCard({
  promptRef,
  prompt,
  negativePrompt,
  promptLimit,
  onPromptChange,
  onNegativeChange,
  onToast,
  onOpenSceneStudio,
}: PromptCardProps) {
  const [negativeOpen, setNegativeOpen] = useState(() => Boolean(negativePrompt.trim()));
  useEffect(() => {
    if (negativePrompt.trim()) setNegativeOpen(true);
  }, [negativePrompt]);

  const overLimit = prompt.length > promptLimit;

  const focusEnhancer = () => {
    if (typeof document === "undefined") return;
    const field = document.querySelector<HTMLElement>('[data-field="prompt_enhancer"]');
    if (!field) {
      onToast("This model has no prompt enhancer setting");
      return;
    }
    field.scrollIntoView({ block: "center", behavior: "smooth" });
    const control = field.querySelector<HTMLElement>("select, input, button");
    control?.focus();
  };

  return (
    <section className="card prompt-card">
      <div className="prompt-head">
        <h3>Prompt</h3>
        <span className={`prompt-count${overLimit ? " over-limit" : ""}`} data-testid="prompt-count">
          {prompt.length} / {promptLimit}
        </span>
      </div>
      <textarea
        ref={promptRef}
        className="pf-textarea prompt-textarea"
        rows={5}
        value={prompt}
        placeholder="Describe what you want to generate…"
        data-testid="generate-prompt"
        onChange={(event) => onPromptChange(event.target.value)}
      />
      {overLimit ? <p className="pf-error">Prompt exceeds the suggested {promptLimit}-character guideline.</p> : null}
      <div className="prompt-actions">
        <button type="button" className="btn btn-quiet btn-xs" data-action="focus-enhancer" onClick={focusEnhancer} title="Go to prompt enhancer settings">
          ⚙ Enhancer
        </button>
        {onOpenSceneStudio ? (
          <button
            type="button"
            className="btn btn-quiet btn-xs"
            data-testid="prompt-open-scene-studio"
            onClick={onOpenSceneStudio}
            title="Build an H3 Ref2Vid storyboard prompt in Scene Studio"
          >
            Scene Studio
          </button>
        ) : null}
        <button
          type="button"
          className="btn btn-quiet btn-xs"
          onClick={async () => {
            const ok = await copyTextFallback(prompt || "");
            onToast(ok ? "Prompt copied" : "Could not copy the prompt", !ok);
          }}
        >
          Copy prompt
        </button>
      </div>

      <details className="negative-details" open={negativeOpen} onToggle={(event) => setNegativeOpen(event.currentTarget.open)}>
        <summary>
          <span>Negative prompt</span>
          <small className="muted">{negativePrompt.trim() ? formatCount(negativePrompt.length, "character") : "empty"}</small>
        </summary>
        <textarea
          className="pf-textarea negative-textarea"
          rows={3}
          value={negativePrompt}
          placeholder="What to avoid (optional)…"
          data-testid="generate-negative"
          onChange={(event) => onNegativeChange(event.target.value)}
        />
      </details>
    </section>
  );
}
