import type { ReactNode } from "react";
import type { SceneStudioSection } from "./types";

export function SceneActionStages({
  sections,
  compact,
  renderSection,
  title,
  moreLabel,
  allLabel,
  compactLabel,
  onToggleAll,
}: {
  sections: SceneStudioSection[];
  compact: boolean;
  renderSection: (section: SceneStudioSection, stageCompact?: boolean) => ReactNode;
  title: string;
  moreLabel: string;
  allLabel: string;
  compactLabel: string;
  onToggleAll: () => void;
}) {
  return (
    <div className="scene-action-stages" data-testid="scene-studio-stages">
      <div className="scene-action-stages-head">
        <span className="cap">{title}</span>
        <button
          type="button"
          className="btn btn-xs btn-quiet"
          data-testid="scene-studio-stages-mode"
          onClick={onToggleAll}
        >
          {compact ? allLabel : compactLabel}
        </button>
      </div>
      <div className="scene-action-stages-list">
        {sections.map((section) => renderSection(section, compact))}
      </div>
      <span className="sr-only" aria-hidden="true">{moreLabel}</span>
    </div>
  );
}
