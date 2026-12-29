import { sceneText, type SceneLang } from "./sceneI18n";
import { isSceneImagePath } from "./sceneGeneration";
import type { SceneHistoryEntry, SceneResultVersion } from "./sceneHistory";

interface SceneResultVersionsProps {
  lang: SceneLang;
  versions: SceneResultVersion[];
  activePath?: string;
  disabled?: boolean;
  onRestore: (entry: SceneHistoryEntry) => void;
  onUseAsReference: (path: string) => void;
  onUseAsStartFrame?: (path: string) => void;
}

function fileName(path: string): string {
  return path.split(/[\\/]/).filter(Boolean).pop() || path;
}

export function SceneResultVersions({
  lang,
  versions,
  activePath,
  disabled = false,
  onRestore,
  onUseAsReference,
  onUseAsStartFrame,
}: SceneResultVersionsProps) {
  const t = (key: Parameters<typeof sceneText>[1], vars?: Record<string, string | number>) => sceneText(lang, key, vars);
  if (versions.length === 0) return null;
  return (
    <section className="scene-result-versions" data-testid="scene-studio-result-versions">
      <div className="scene-result-versions-head">
        <h3>{t("resultVersionsTitle")}</h3>
        <p className="muted scene-refs-hint">{t("resultVersionsHint")}</p>
      </div>
      <div className="scene-result-versions-grid">
        {versions.map(({ entry, result }) => {
          const active = activePath === result.path;
          return (
            <article
              key={entry.id}
              className={`scene-result-version${active ? " is-active" : ""}`}
              data-testid="scene-studio-result-version"
              data-result-path={result.path}
            >
              <div className="scene-result-version-head">
                <span className="cap">
                  {result.kind === "image" ? t("generateNowImage") : t("generateNowVideo")}
                </span>
                <span className="muted">
                  {new Date(result.at).toLocaleString(lang === "ru" ? "ru-RU" : "en-US", {
                    dateStyle: "short",
                    timeStyle: "short",
                  })}
                </span>
              </div>
              <p className="scene-result-version-file" title={result.path}>{fileName(result.path)}</p>
              <p className="muted scene-result-version-model">{result.modelName || result.modelType}</p>
              <p className="scene-result-version-prompt" title={entry.prompt}>{entry.prompt}</p>
              <div className="scene-refs-toolbar">
                <button
                  type="button"
                  className="btn btn-xs btn-secondary"
                  data-testid="scene-studio-result-version-restore"
                  disabled={disabled}
                  onClick={() => onRestore(entry)}
                >
                  {t("resultVersionRestore")}
                </button>
                <button
                  type="button"
                  className="btn btn-xs btn-secondary"
                  data-testid="scene-studio-result-version-reference"
                  disabled={disabled}
                  onClick={() => onUseAsReference(result.path)}
                >
                  {t("useResultAsReference")}
                </button>
                {onUseAsStartFrame && isSceneImagePath(result.path) && (
                  <button
                    type="button"
                    className="btn btn-xs btn-secondary"
                    data-testid="scene-studio-result-version-start-frame"
                    disabled={disabled}
                    onClick={() => onUseAsStartFrame(result.path)}
                  >
                    {t("useResultAsStartFrame")}
                  </button>
                )}
                {active && (
                  <span className="scene-result-version-active" data-testid="scene-studio-result-version-current">
                    {t("resultVersionCurrent")}
                  </span>
                )}
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}
