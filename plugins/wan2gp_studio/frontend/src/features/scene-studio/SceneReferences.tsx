import { useRef, useState, type ChangeEvent } from "react";
import { uploadMediaFile } from "../../api/media";
import { ConfirmDialog } from "../../components/ModalDialog";
import { MediaPickerDialog, type PickedMedia } from "../media/MediaPickerDialog";
import { Thumbnail } from "../media/Thumbnail";
import { validateMediaFile } from "../parameters/mediaRoles";
import { sceneText, type SceneLang } from "./sceneI18n";
import {
  DEFAULT_REFERENCE_SUBJECTS,
  REFERENCE_ROLES,
  REFERENCE_TEMPLATES,
  applyReferenceTemplate,
  normalizeReferenceRoles,
  reorderReferences,
} from "./sceneReferenceRoles";
import type { StudioSceneMetaV2 } from "./sceneMeta";
import type { SceneReference } from "./types";

export const MAX_SCENE_REFS = 9;

interface SceneReferencesProps {
  refs: SceneReference[];
  onChange: (refs: SceneReference[]) => void;
  compatible: boolean;
  disabled?: boolean;
  lang: SceneLang;
  meta?: StudioSceneMetaV2;
  onMetaChange?: (meta: StudioSceneMetaV2) => void;
  subjects?: string[];
  onInsertPicture?: (index: number) => void;
}

export function SceneReferences({
  refs,
  onChange,
  compatible,
  disabled = false,
  lang,
  meta,
  onMetaChange,
  subjects = [],
  onInsertPicture,
}: SceneReferencesProps) {
  const t = (key: Parameters<typeof sceneText>[1], vars?: Record<string, string | number>) => sceneText(lang, key, vars);
  const inputRef = useRef<HTMLInputElement>(null);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState("");
  const [dragIndex, setDragIndex] = useState<number | null>(null);
  const [overIndex, setOverIndex] = useState<number | null>(null);
  const [pendingPicture, setPendingPicture] = useState<number | null>(null);
  const [templateNote, setTemplateNote] = useState("");
  const remaining = Math.max(0, MAX_SCENE_REFS - refs.length);
  const locked = disabled || uploading || !compatible;
  const subjectChoices = Array.from(new Set([
    ...(subjects ?? []),
    ...DEFAULT_REFERENCE_SUBJECTS,
  ]));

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
    onChange(reorderReferences(refs, index, target));
  };

  const dropAt = (target: number, source: number | null) => {
    setOverIndex(null);
    setDragIndex(null);
    if (source === null || source === target) return;
    onChange(reorderReferences(refs, source, target));
  };

  const remove = (index: number) => {
    onChange(refs.filter((_, itemIndex) => itemIndex !== index));
  };

  const bindingFor = (path: string) => meta?.references.find((binding) => binding.path === path);
  const updateBinding = (path: string, patch: { subject?: string; roles?: string[] }) => {
    if (!meta || !onMetaChange) return;
    const binding = bindingFor(path);
    if (!binding) {
      const next = meta.references.map((item) => (item.path === path ? { ...item, ...patch } : item));
      onMetaChange({ ...meta, references: next });
      return;
    }
    onMetaChange({
      ...meta,
      references: meta.references.map((item) => (item.id === binding.id ? { ...item, ...patch } : item)),
    });
  };

  const toggleRole = (path: string, role: string, checked: boolean) => {
    const current = normalizeReferenceRoles(bindingFor(path)?.roles) ?? [];
    const next = checked ? [...current, role] : current.filter((item) => item !== role);
    updateBinding(path, { roles: next });
  };

  const applyTemplate = (templateId: string) => {
    if (!meta || !onMetaChange || !templateId) return;
    const template = REFERENCE_TEMPLATES.find((item) => item.id === templateId);
    if (!template) return;
    const result = applyReferenceTemplate(meta, refs, template, lang);
    onMetaChange(result.meta);
    setTemplateNote(result.warnings.join(" · "));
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
          {templateNote && (
            <p className="muted scene-refs-warning" role="status" data-testid="scene-studio-ref-template-warning">
              {templateNote}
            </p>
          )}
          {refs.length === 0 ? (
            <p className="muted empty-state scene-refs-empty">
              {t("refsEmpty", { max: MAX_SCENE_REFS })}
            </p>
          ) : (
            <ol className="scene-ref-list">
              {refs.map((item, index) => {
                const binding = bindingFor(item.path);
                const roles = normalizeReferenceRoles(binding?.roles) ?? [];
                const subject = binding?.subject ?? "";
                return (
                  <li
                    className={`media-slot scene-ref-item${dragIndex === index ? " is-dragging" : ""}${overIndex === index ? " is-drop-target" : ""}`}
                    key={item.path}
                    data-testid="scene-studio-ref-item"
                    draggable={!locked}
                    onDragStart={(event) => {
                      setDragIndex(index);
                      event.dataTransfer.effectAllowed = "move";
                      event.dataTransfer.setData("application/x-scene-reference", String(index));
                    }}
                    onDragOver={(event) => {
                      if (locked) return;
                      event.preventDefault();
                      setOverIndex(index);
                    }}
                    onDragLeave={() => setOverIndex((current) => (current === index ? null : current))}
                    onDrop={(event) => {
                      if (locked) return;
                      event.preventDefault();
                      const raw = event.dataTransfer.getData("application/x-scene-reference");
                      const source = raw === "" ? dragIndex : Number(raw);
                      dropAt(index, Number.isFinite(source) ? source : null);
                    }}
                    onDragEnd={() => { setDragIndex(null); setOverIndex(null); }}
                  >
                    <span className="stage-badge scene-ref-badge">Picture {index + 1}</span>
                    <span className="media-slot-thumb scene-ref-thumb">
                      {item.id ? <Thumbnail id={item.id} /> : <span className="muted">{t("noPreview")}</span>}
                    </span>
                    <span className="media-slot-info scene-ref-info">
                      <strong title={item.name}>{item.name}</strong>
                      <small className="muted" title={item.path}>{item.path}</small>
                      {roles.length > 0 && (
                        <span className="scene-ref-role-badges">
                          {roles.map((role) => <span className="chip" key={role}>{role}</span>)}
                          {subject && <span className="chip">{subject}</span>}
                        </span>
                      )}
                    </span>
                    <span className="btn-row scene-ref-actions">
                      {onInsertPicture && (
                        <button
                          type="button"
                          className="btn btn-xs btn-quiet"
                          title={lang === "ru" ? `Вставить <Picture ${index + 1}> в промпт` : `Insert <Picture ${index + 1}> into prompt`}
                          aria-label={lang === "ru" ? `Вставить Picture ${index + 1}` : `Insert Picture ${index + 1}`}
                          data-testid="scene-studio-ref-insert-tag"
                          disabled={locked}
                          onClick={() => setPendingPicture(index)}
                        >
                          +Picture
                        </button>
                      )}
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
                    {meta && onMetaChange && (
                      <details className="scene-ref-roles">
                        <summary>
                          {lang === "ru" ? "Роли и субъект" : "Roles & subject"}
                          {roles.length > 0 ? ` · ${roles.join(", ")}` : ""}
                        </summary>
                        <div className="scene-library-tools scene-ref-role-tools">
                          <label>
                            {lang === "ru" ? "Субъект" : "Subject"}
                            <select
                              aria-label={`Subject ${index + 1}`}
                              value={subjectChoices.includes(subject) ? subject : ""}
                              onChange={(event) => updateBinding(item.path, { subject: event.target.value || undefined })}
                            >
                              <option value="">—</option>
                              {subjectChoices.map((choice) => (
                                <option key={choice} value={choice}>{choice}</option>
                              ))}
                            </select>
                          </label>
                          <input
                            type="text"
                            aria-label={`Custom subject ${index + 1}`}
                            placeholder={lang === "ru" ? "Свой субъект" : "Custom subject"}
                            maxLength={80}
                            value={subjectChoices.includes(subject) ? "" : subject}
                            onChange={(event) => updateBinding(item.path, { subject: event.target.value || undefined })}
                          />
                          <label>
                            {lang === "ru" ? "Шаблон" : "Template"}
                            <select
                              aria-label={`Reference template ${index + 1}`}
                              value=""
                              onChange={(event) => applyTemplate(event.target.value)}
                            >
                              <option value="">—</option>
                              {REFERENCE_TEMPLATES.map((template) => (
                                <option key={template.id} value={template.id}>
                                  {template.label[lang]} — {template.hint[lang]}
                                </option>
                              ))}
                            </select>
                          </label>
                        </div>
                        <div className="checks scene-ref-role-checks">
                          {REFERENCE_ROLES.map((role) => (
                            <label key={role}>
                              <input
                                type="checkbox"
                                checked={roles.includes(role)}
                                onChange={(event) => toggleRole(item.path, role, event.target.checked)}
                              />
                              {" "}{role}
                            </label>
                          ))}
                        </div>
                      </details>
                    )}
                  </li>
                );
              })}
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
      {pendingPicture !== null && onInsertPicture && (
        <ConfirmDialog
          title={lang === "ru" ? "Вставить Picture в промпт?" : "Insert Picture into prompt?"}
          description={lang === "ru"
            ? `В конец текущего промпта будет добавлен тег <Picture ${pendingPicture + 1}>. Промпт изменится только после подтверждения.`
            : `<Picture ${pendingPicture + 1}> will be appended to the current prompt. Nothing changes before you confirm.`}
          confirmLabel={lang === "ru" ? "Вставить" : "Insert"}
          cancelLabel={lang === "ru" ? "Отмена" : "Cancel"}
          onConfirm={() => {
            const index = pendingPicture;
            setPendingPicture(null);
            onInsertPicture(index);
          }}
          onCancel={() => setPendingPicture(null)}
        />
      )}
    </section>
  );
}
