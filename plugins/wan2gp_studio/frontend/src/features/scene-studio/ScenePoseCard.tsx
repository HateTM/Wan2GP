import { Thumbnail } from "../media/Thumbnail";
import { sceneText, type SceneLang } from "./sceneI18n";
import type { ScenePoseState } from "./types";

interface ScenePoseCardProps {
  lang: SceneLang;
  pose: ScenePoseState | null;
  modelType: string | null;
  canOpen: boolean;
  needsModel: boolean;
  pending: boolean;
  disabled?: boolean;
  onOpen: () => void;
  onClear: () => void;
}

export function ScenePoseCard({
  lang,
  pose,
  modelType,
  canOpen,
  needsModel,
  pending,
  disabled = false,
  onOpen,
  onClear,
}: ScenePoseCardProps) {
  const t = (key: Parameters<typeof sceneText>[1], vars?: Record<string, string | number>) => sceneText(lang, key, vars);
  return (
    <section className="card scene-pose-card" data-testid="scene-studio-pose">
      <div className="scene-refs-head">
        <div>
          <h3>{t("poseTitle")}</h3>
          <p className="muted scene-refs-hint">{t("poseHint")}</p>
        </div>
        <span className="chip scene-refs-count" data-testid="scene-studio-pose-state">
          {pose ? t("poseReady") : t("poseNone")}
        </span>
      </div>
      {pose ? (
        <div className="media-slot scene-pose-item" data-testid="scene-studio-pose-item">
          <span className="stage-badge scene-ref-badge">{pose.mapKind}</span>
          <span className="media-slot-thumb scene-ref-thumb">
            {pose.mediaId ? <Thumbnail id={pose.mediaId} /> : <span className="muted">{t("noPreview")}</span>}
          </span>
          <span className="media-slot-info scene-ref-info">
            <strong title={pose.name || pose.path}>{pose.name || pose.path}</strong>
            <small className="muted" title={pose.path}>
              {modelType || pose.modelType} → {pose.targetKey}
            </small>
          </span>
          <span className="btn-row scene-ref-actions">
            <button
              type="button"
              className="btn btn-xs btn-secondary"
              data-testid="scene-studio-pose-edit"
              disabled={disabled || !canOpen}
              onClick={onOpen}
            >
              {t("poseEdit")}
            </button>
            <button
              type="button"
              className="btn btn-xs btn-quiet"
              data-testid="scene-studio-pose-remove"
              disabled={disabled}
              onClick={onClear}
            >
              {t("poseRemove")}
            </button>
          </span>
        </div>
      ) : (
        <p className="muted empty-state scene-pose-empty" data-testid="scene-studio-pose-empty">
          {t("poseEmpty")}
        </p>
      )}
      {needsModel ? (
        <p className="muted scene-refs-warning" data-testid="scene-studio-pose-needs-model">{t("poseNoModel")}</p>
      ) : pending && !pose ? (
        <p className="muted scene-refs-warning" data-testid="scene-studio-pose-loading">{t("poseModelLoading")}</p>
      ) : !canOpen && !pose ? (
        <p className="muted scene-refs-warning" data-testid="scene-studio-pose-unsupported">{t("poseUnsupported")}</p>
      ) : null}
      {!pose && (
        <div className="scene-refs-toolbar">
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            data-testid="scene-studio-pose-open"
            disabled={disabled || !canOpen}
            onClick={onOpen}
          >
            {t("poseOpen")}
          </button>
        </div>
      )}
    </section>
  );
}
