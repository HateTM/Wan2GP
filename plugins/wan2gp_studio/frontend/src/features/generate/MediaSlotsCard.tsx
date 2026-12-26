import { useEffect, useMemo, useRef, useState } from "react";
import type { ModelDetailResponse } from "../../api/types";
import { uploadMediaFile } from "../../api/media";
import { apiUrl } from "../../api/client";
import { MediaPickerDialog } from "../media/MediaPickerDialog";
import { formatApiError, formatCount, slotLabel } from "../../utils/format";
import {
  addSlotPaths,
  availableExtraAttachmentKeys,
  basename,
  computeMediaSlots,
  getSlotPaths,
  kindForAttachmentKey,
  removeSlotPathAt,
  setSlotPaths,
  validateMediaFile,
  type MediaSlotSpec,
} from "../parameters/mediaRoles";

export interface MediaSlotsCardProps {
  detail: ModelDetailResponse;
  settings: Record<string, unknown>;
  onChange: (next: Record<string, unknown>) => void;
  onToast: (message: string, isError?: boolean) => void;
  onOpenPose?: (targetKey: string) => void;
}

interface SlotMetaInfo {
  id?: string;
  name: string;
}

export function MediaSlotsCard({ detail, settings, onChange, onToast, onOpenPose }: MediaSlotsCardProps) {
  const slots = useMemo(() => computeMediaSlots(detail, settings), [detail, settings]);
  const [metaByPath, setMetaByPath] = useState<Record<string, SlotMetaInfo>>({});
  const [busy, setBusy] = useState<Record<string, boolean>>({});
  const [extraKey, setExtraKey] = useState("");
  const [open, setOpen] = useState(() => slots.length > 0);
  const [pickerSlot, setPickerSlot] = useState<MediaSlotSpec | null>(null);

  const inputRefs = useRef<Record<string, HTMLInputElement | null>>({});
  const controllersRef = useRef<Map<string, AbortController>>(new Map());
  const extraInputRef = useRef<HTMLInputElement | null>(null);

  // Never leave uploads running after unmount.
  useEffect(() => {
    const controllers = controllersRef.current;
    return () => {
      for (const controller of controllers.values()) controller.abort();
      controllers.clear();
    };
  }, []);

  const extraKeys = useMemo(
    () => availableExtraAttachmentKeys(slots.map((slot) => slot.key)),
    [slots],
  );

  const setKeyBusy = (key: string, value: boolean) => setBusy((prev) => ({ ...prev, [key]: Boolean(value) }));

  const uploadIntoSlot = async (slot: MediaSlotSpec, files: FileList | null) => {
    if (!files || files.length === 0) return;
    const fileList = Array.from(files).slice(0, slot.multiple ? 32 : 1);
    // One controller per batch: busy stays true for the whole multi-upload and stops with the batch.
    controllersRef.current.get(slot.key)?.abort();
    const batchController = new AbortController();
    controllersRef.current.set(slot.key, batchController);
    setKeyBusy(slot.key, true);
    try {
      for (const file of fileList) {
        const check = validateMediaFile(file, slot.kind);
        if (!check.ok) {
          onToast(check.error || "Invalid file", true);
          continue;
        }
        try {
          const { item } = await uploadMediaFile(file, undefined, batchController.signal);
          const path = String(item.path || "");
          if (!path) throw new Error("Upload response did not include a path");
          setMetaByPath((prev) => ({
            ...prev,
            [path]: { id: item.id ? String(item.id) : undefined, name: String(item.name || file.name) },
          }));
          onChange(addSlotPaths(settingsRef.current, slot.key, [path]));
          onToast(`${file.name} attached to ${slot.label}`);
        } catch (error) {
          if ((error as Error)?.name === "AbortError") onToast(`Upload cancelled for ${file.name}`);
          else onToast(formatApiError(error, "Could not upload this file."), true);
          if ((error as Error)?.name === "AbortError") break;
        }
      }
    } finally {
      if (controllersRef.current.get(slot.key) === batchController) {
        controllersRef.current.delete(slot.key);
        setKeyBusy(slot.key, false);
      }
    }
  };

  // Keep a ref to the latest settings so async upload completions never clobber
  // edits made while the upload was in flight.
  const settingsRef = useRef(settings);
  settingsRef.current = settings;

  useEffect(() => {
    if (extraKeys.length && !extraKeys.includes(extraKey)) setExtraKey(extraKeys[0]);
    else if (!extraKeys.length) setExtraKey("");
  }, [extraKeys, extraKey]);

  return (
    <section className="card media-slots-card">
      <details open={open} onToggle={(event) => setOpen(event.currentTarget.open)}>
        <summary className="media-slots-summary">
          <h3>Media inputs</h3>
          <span className="muted">{formatCount(slots.length, "slot")}</span>
        </summary>

        {slots.length > 0 ? (
          <div className="media-slot-list">
            {slots.map((slot) => {
              const paths = getSlotPaths(settings, slot.key);
              const firstPath = paths[0] || "";
              const meta = firstPath ? metaByPath[firstPath] : undefined;
              const isBusy = Boolean(busy[slot.key]);
              return (
                <div className="media-slot" key={slot.key} data-slot={slot.key} data-testid={`media-slot-${slot.key}`}>
                  <div className="media-slot-main">
                    <span className="media-slot-thumb" aria-hidden="true">
                      {meta?.id ? (
                        <img src={apiUrl(`media/${encodeURIComponent(meta.id)}/thumbnail`)} alt="" loading="lazy" />
                      ) : (
                        <span>{slot.kind === "video" ? "▶" : slot.kind === "audio" ? "♪" : "▣"}</span>
                      )}
                    </span>
                    <div className="media-slot-info">
                      <strong>{slot.label} <small className="muted">→ {slot.key}</small></strong>
                      <small className="media-slot-value muted" title={paths.join(", ") || undefined}>
                        {isBusy
                          ? "Uploading…"
                          : paths.length
                            ? (paths.length > 1 ? `${paths.length} files: ${meta?.name || basename(firstPath)}` : (meta?.name || basename(firstPath)))
                            : "No file selected"}
                      </small>
                    </div>
                    <input
                      ref={(el) => { inputRefs.current[slot.key] = el; }}
                      type="file"
                      hidden
                      accept={slot.accept}
                      multiple={slot.multiple}
                      data-slot-input={slot.key}
                      onChange={(event) => {
                        void uploadIntoSlot(slot, event.target.files);
                        event.target.value = "";
                      }}
                    />
                    <button
                      type="button"
                      className="btn btn-xs btn-quiet"
                      disabled={isBusy}
                      title="Choose from Media Center"
                      data-action="gallery-slot"
                      onClick={() => setPickerSlot(slot)}
                    >
                      Gallery
                    </button>
                    <button
                      type="button"
                      className="btn btn-xs btn-quiet"
                      disabled={isBusy}
                      data-action="pick-slot"
                      onClick={() => inputRefs.current[slot.key]?.click()}
                    >
                      {paths.length ? (slot.multiple ? "Add" : "Replace") : "Pick"}
                    </button>
                    {onOpenPose && (slot.key === "image_start" || slot.key === "image_guide" || slot.key === "image_refs") ? (
                      <button
                        type="button"
                        className="btn btn-xs btn-quiet"
                        disabled={isBusy}
                        title="Open 3D Pose & Camera for this slot"
                        data-action="open-slot-pose"
                        data-slot-pose={slot.key}
                        onClick={() => onOpenPose(slot.key)}
                      >
                        Pose
                      </button>
                    ) : null}
                    {paths.length > 0 && !isBusy ? (
                      <button
                        type="button"
                        className="btn btn-xs btn-quiet"
                        title={`Clear ${slotLabel(slot.key)}`}
                        aria-label={`Clear ${slotLabel(slot.key)}`}
                        onClick={() => onChange(setSlotPaths(settings, slot.key, []))}
                      >
                        ✕
                      </button>
                    ) : null}
                    {isBusy ? (
                      <button
                        type="button"
                        className="btn btn-xs btn-quiet"
                        onClick={() => controllersRef.current.get(slot.key)?.abort()}
                      >
                        Cancel
                      </button>
                    ) : null}
                  </div>
                  {slot.multiple && paths.length > 0 ? (
                    <ul className="media-ref-chips">
                      {paths.map((path, index) => (
                        <li key={`${path}-${index}`} className="media-ref-chip" title={path}>
                          <span>{metaByPath[path]?.name || basename(path)}</span>
                          <button
                            type="button"
                            aria-label={`Remove ${basename(path)}`}
                            onClick={() => onChange(removeSlotPathAt(settings, slot.key, index))}
                          >
                            ✕
                          </button>
                        </li>
                      ))}
                    </ul>
                  ) : null}
                </div>
              );
            })}
          </div>
        ) : (
          <p className="muted media-no-slots">This model runs from prompt alone; extra WanGP attachments can still be attached below.</p>
        )}

        {onOpenPose ? (
          <div className="extra-attachment-row pose-slot-toolbar">
            <button
              type="button"
              className="btn btn-xs btn-quiet"
              onClick={() => onOpenPose("")}
              data-testid="open-pose-general"
            >
              3D Pose &amp; Camera
            </button>
            <span className="muted">Render a pose / depth / silhouette map for this model</span>
          </div>
        ) : null}

        {extraKeys.length > 0 ? (
          <div className="extra-attachment-row">
            <select
              className="pf-select"
              aria-label="Additional attachment key"
              value={extraKey}
              onChange={(event) => setExtraKey(event.target.value)}
              data-testid="extra-attachment-key"
            >
              {extraKeys.map((key) => <option key={key} value={key}>{slotLabel(key)} ({key})</option>)}
            </select>
            <button
              type="button"
              className="btn btn-xs btn-quiet"
              disabled={!extraKey || Boolean(busy[extraKey])}
              onClick={() => extraInputRef.current?.click()}
            >
              {extraKey && busy[extraKey] ? "Uploading…" : "Attach"}
            </button>
            <input
              ref={extraInputRef}
              type="file"
              hidden
              multiple={extraKey === "image_refs"}
              onChange={(event) => {
                const spec: MediaSlotSpec = {
                  key: extraKey,
                  label: extraKey,
                  purpose: "",
                  kind: kindForAttachmentKey(extraKey),
                  accept: "",
                  multiple: extraKey === "image_refs",
                };
                void uploadIntoSlot(spec, event.target.files);
                event.target.value = "";
              }}
            />
          </div>
        ) : null}
      </details>
      {pickerSlot ? (
        <MediaPickerDialog
          kind={pickerSlot.kind}
          multiple={pickerSlot.multiple}
          maxItems={pickerSlot.multiple ? 32 : 1}
          onSelect={(items) => {
            const paths = items.map((item) => item.path);
            const metaPatch: Record<string, SlotMetaInfo> = {};
            for (const item of items) metaPatch[item.path] = { id: item.id, name: item.name };
            setMetaByPath((prev) => ({ ...prev, ...metaPatch }));
            onChange(addSlotPaths(settingsRef.current, pickerSlot.key, paths));
            onToast(`${formatCount(items.length, "file")} from Library attached to ${pickerSlot.label}`);
          }}
          onClose={() => setPickerSlot(null)}
        />
      ) : null}
    </section>
  );
}
