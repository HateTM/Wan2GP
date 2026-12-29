import { useRef, useState, type ChangeEvent } from "react";
import { uploadMediaFile } from "../../api/media";
import { MediaPickerDialog, type PickedMedia } from "../media/MediaPickerDialog";
import { Thumbnail } from "../media/Thumbnail";
import { validateMediaFile } from "../parameters/mediaRoles";
import { sceneText, type SceneLang } from "./sceneI18n";
import type { SceneReference } from "./types";

export const MAX_SCENE_REFS = 9;

interface SceneReferencesProps {
  refs: SceneReference[];
  onChange: (refs: SceneReference[]) => void;
  compatible: boolean;
  disabled?: boolean;
  lang: SceneLang;
}

export function SceneReferences({ refs, onChange, compatible, disabled = false, lang }: SceneReferencesProps) {
  const t = (key: Parameters<typeof sceneText>[1], vars?: Record<string, string | number>) => sceneText(lang, key, vars);
  const inputRef = useRef<HTMLInputElement>(null);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState("");
  const remaining = Math.max(0, MAX_SCENE_REFS - refs.length);
  const locked = disabled || uploading || !compatible;

  const appendRefs = (incoming: SceneReference[]) => {
    const next = [...refs];
    for (const item of incoming) {
      const path = item.path.trim();
      if (!path) continue;
      if (next.some((existing) => existing.path === path)) continue;
      if (next.length >= MAX_SCENE_REFS) break;
      next.push({ ...item, path, name: item.name || path });
    }
    onChange(next);
  };

  const onFilesPicked = async (event: ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(event.target.files ?? []);
    event.target.value = "";
    if (!files.length || !compatible) return;
    const accepted: File[] = [];
    for (const file of files) {
      const check = validateMediaFile(file, "image");
      if (!check.ok) {
        setError(t("refBadFormat", { name: file.name }));
        continue;
      }
      accepted.push(file);
    }
    if (!accepted.length) return;
    const limited = accepted.slice(0, remaining);
    if (accepted.length > remaining) {
      setError(t("refLimit", { max: MAX_SCENE_REFS }));
    } else {
      setError("");
    }
    if (!limited.length) {
      setError(t("refLimitHit", { max: MAX_SCENE_REFS }));
      return;
    }
    setUploading(true);
    setProgress(0);
    let next = [...refs];
    try {
      for (let index = 0; index < limited.length; index += 1) {
        const file = limited[index];
        try {
          const { item } = await uploadMediaFile(file, (percent) => {
            setProgress(Math.round(((index + percent / 100) / limited.length) * 100));
          });
          const path = String(item.path ?? "").trim();
          if (!path) throw new Error(t("refNoPath", { name: file.name }));
          const id = item.id ? String(item.id) : undefined;
          const name = String(item.name ?? file.name ?? path);
          if (!next.some((existing) => existing.path === path) && next.length < MAX_SCENE_REFS) {
            next = [...next, { path, id, name }];
            onChange(next);
          }
        } catch (uploadError) {
          setError(
            uploadError instanceof Error && uploadError.message
              ? uploadError.message
              : t("refUploadFailed", { name: file.name }),
          );
        }
      }
      setProgress(100);
    } finally {
      setUploading(false);
    }
  };

  const onLibraryPicked = (items: PickedMedia[]) => {
    if (items.length > remaining) {
      setError(t("refLimit", { max: MAX_SCENE_REFS }));
    } else {
      setError("");
    }
    appendRefs(items.slice(0, remaining).map((item) => ({ path: item.path, id: item.id, name: item.name })));
  };

  const move = (index: number, delta: number) => {
    const target = index + delta;
    if (target < 0 || target >= refs.length) return;
    const next = refs.slice();
    const [moved] = next.splice(index, 1);
    next.splice(target, 0, moved);
    onChange(next);
  };

  const remove = (index: number) => {
    onChange(refs.filter((_, itemIndex) => itemIndex !== index));
  };

  return (
    <section className="card scene-refs-card" data-testid="scene-studio-refs">
      <div className="scene-refs-head">
        <div>
          <h3>{t("refsTitle")}</h3>
          <p className="muted scene-refs-hint">
            {lang === "ru" ? (
              <>
                Изображения из Media Center подставляются в Generate как <code>image_refs</code> в том же порядке.
                Номер <b>Picture N</b> соответствует тегу <code>&lt;Picture N&gt;</code> в промпте.
              </>
            ) : (
              <>
                Images from the Media Center are passed to Generate as <code>image_refs</code> in the same order.
                The <b>Picture N</b> number matches the <code>&lt;Picture N&gt;</code> tag in the prompt.
              </>
            )}
          </p>
        </div>
        <span className="chip scene-refs-count" data-testid="scene-studio-refs-count">
          {refs.length} / {MAX_SCENE_REFS}
        </span>
      </div>
      {!compatible && (
        <p className="muted scene-refs-warning" data-testid="scene-studio-refs-warning">
          {t("refsIncompatible")}
        </p>
      )}
      {compatible && (
        <>
          <div className="scene-refs-toolbar">
            <label className={`btn btn-secondary btn-sm scene-ref-upload${locked ? " disabled" : ""}`}>
              {uploading ? t("uploading", { p: progress }) : t("uploadFiles")}
              <input
                ref={inputRef}
                type="file"
                accept="image/*"
                multiple
                disabled={locked || remaining === 0}
                data-testid="scene-studio-ref-input"
                onChange={(event) => void onFilesPicked(event)}
              />
            </label>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              data-testid="scene-studio-ref-pick"
              disabled={locked || remaining === 0}
              onClick={() => setPickerOpen(true)}
            >
              {t("fromLibrary")}
            </button>
            {refs.length > 0 && (
              <button
                type="button"
                className="btn btn-quiet btn-sm"
                data-testid="scene-studio-ref-clear"
                disabled={locked}
                onClick={() => onChange([])}
              >
                {t("clearRefs")}
              </button>
            )}
          </div>
          {uploading && (
            <div className="scene-ref-progress" role="progressbar" aria-valuenow={progress} aria-valuemin={0} aria-valuemax={100}>
              <span style={{ width: `${progress}%` }} />
            </div>
          )}
          {error && <p className="error-text" role="alert" data-testid="scene-studio-ref-error">{error}</p>}
          {refs.length === 0 ? (
            <p className="muted empty-state scene-refs-empty">
              {t("refsEmpty", { max: MAX_SCENE_REFS })}
            </p>
          ) : (
            <ol className="scene-ref-list">
              {refs.map((item, index) => (
                <li className="media-slot scene-ref-item" key={item.path} data-testid="scene-studio-ref-item">
                  <span className="stage-badge scene-ref-badge">Picture {index + 1}</span>
                  <span className="media-slot-thumb scene-ref-thumb">
                    {item.id ? <Thumbnail id={item.id} /> : <span className="muted">{t("noPreview")}</span>}
                  </span>
                  <span className="media-slot-info scene-ref-info">
                    <strong title={item.name}>{item.name}</strong>
                    <small className="muted" title={item.path}>{item.path}</small>
                  </span>
                  <span className="btn-row scene-ref-actions">
                    <button
                      type="button"
                      className="btn btn-xs btn-quiet"
                      aria-label={t("moveUp", { n: index + 1 })}
                      title={t("moveUpTitle")}
                      data-testid="scene-studio-ref-up"
                      disabled={locked || index === 0}
                      onClick={() => move(index, -1)}
                    >
                      ↑
                    </button>
                    <button
                      type="button"
                      className="btn btn-xs btn-quiet"
                      aria-label={t("moveDown", { n: index + 1 })}
                      title={t("moveDownTitle")}
                      data-testid="scene-studio-ref-down"
                      disabled={locked || index === refs.length - 1}
                      onClick={() => move(index, 1)}
                    >
                      ↓
                    </button>
                    <button
                      type="button"
                      className="btn btn-xs btn-quiet"
                      aria-label={t("removeRef", { n: index + 1 })}
                      title={t("removeRefTitle")}
                      data-testid="scene-studio-ref-remove"
                      disabled={locked}
                      onClick={() => remove(index)}
                    >
                      ✕
                    </button>
                  </span>
                </li>
              ))}
            </ol>
          )}
        </>
      )}
      {pickerOpen && (
        <MediaPickerDialog
          kind="image"
          multiple
          maxItems={remaining}
          onSelect={onLibraryPicked}
          onClose={() => setPickerOpen(false)}
        />
      )}
    </section>
  );
}
