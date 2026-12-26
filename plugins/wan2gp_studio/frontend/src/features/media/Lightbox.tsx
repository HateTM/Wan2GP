import { useEffect, useLayoutEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiUrl } from "../../api/client";
import { getMediaDetail, getSendToTargets, sendMediaTo } from "../../api/media";
import { useMediaUiStore } from "./mediaUiStore";
import { generateUiStore, useGenerateUiStore } from "../generate/generateUiStore";
import { useWorkflowUiStore } from "../workflow/workflowUiStore";
import { jobsStore } from "../queue/jobsManager";
import { computeMediaSlots } from "../parameters/mediaRoles";
import { formatApiError, formatBytes, formatDuration, kindLabel, slotLabel } from "../../utils/format";

const FALLBACK_IMAGE_SLOTS = ["image_start", "image_refs", "image_guide"];

export function MediaLightboxHost() {
  const mediaId = useMediaUiStore((s) => s.lightboxMediaId);
  const close = useMediaUiStore((s) => s.closeLightbox);
  if (!mediaId) return null;
  return <Lightbox mediaId={mediaId} onClose={close} />;
}

export function Lightbox({ mediaId, onClose }: { mediaId: string; onClose: () => void }) {
  const detailQuery = useQuery({
    queryKey: ["media", "detail", mediaId],
    queryFn: () => getMediaDetail(mediaId),
    staleTime: 30_000,
    gcTime: 60_000,
  });
  const targetsQuery = useQuery({
    queryKey: ["sendto", "targets"],
    queryFn: getSendToTargets,
    staleTime: 60_000,
    gcTime: 120_000,
  });
  const selectedModel = useGenerateUiStore((s) => s.selectedModel);
  const modelDetailQuery = useQuery({
    queryKey: ["model-detail", "lightbox-slot", selectedModel],
    enabled: Boolean(selectedModel),
    queryFn: async () => {
      const mod = await import("../../api/models");
      return mod.getModelDetail(String(selectedModel));
    },
    staleTime: 60_000,
    gcTime: 120_000,
  });

  const item = detailQuery.data?.item;
  const metadata = detailQuery.data?.metadata;
  const [imageSlot, setImageSlot] = useState("image_start");
  const [sendTargetIdx, setSendTargetIdx] = useState(0);
  const [sendBusy, setSendBusy] = useState(false);
  const [sendResult, setSendResult] = useState<{ url: string; handoff_id: string } | null>(null);
  const [sendError, setSendError] = useState("");

  useEffect(() => {
    setSendResult(null);
    setSendError("");
    setSendTargetIdx(0);
  }, [mediaId]);

  const dialogRef = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    const dialog = dialogRef.current!;
    const opener = document.activeElement;
    dialog.showModal();
    return () => {
      dialog.close();
      if (opener instanceof HTMLElement && opener.isConnected) opener.focus();
    };
  }, []);

  function cycleFocus(event: KeyboardEvent<HTMLDialogElement>) {
    if (event.key !== "Tab") return;
    const controls = Array.from(event.currentTarget.querySelectorAll<HTMLElement>(
      "button:enabled, select:enabled, a[href], summary, audio[controls], video[controls]",
    )).filter((control) => control.getClientRects().length > 0);
    const first = controls[0];
    const last = controls.at(-1);
    if (event.shiftKey ? document.activeElement === first : document.activeElement === last) {
      event.preventDefault();
      (event.shiftKey ? last : first)?.focus();
    }
  }

  const validImageSlots = useMemo(() => {
    const detail = modelDetailQuery.data;
    if (selectedModel && detail) {
      const slots = computeMediaSlots(detail, {})
        .filter((slot) => slot.kind === "image")
        .map((slot) => slot.key);
      return slots.length ? slots : FALLBACK_IMAGE_SLOTS;
    }
    return FALLBACK_IMAGE_SLOTS;
  }, [modelDetailQuery.data, selectedModel]);

  useEffect(() => {
    if (!validImageSlots.includes(imageSlot)) setImageSlot(validImageSlots[0] || "image_start");
  }, [validImageSlots, imageSlot]);

  const compatibleTargets = useMemo(() => {
    const list = targetsQuery.data?.targets || [];
    const kind = item?.kind;
    return list.filter((t) => t.enabled && (!t.accepts.length || !kind || t.accepts.includes(kind)));
  }, [targetsQuery.data, item?.kind]);

  const chosenSendTarget = compatibleTargets[sendTargetIdx] || compatibleTargets[0] || null;
  const metaPrompt = useMemo(() => {
    if (!metadata || typeof metadata !== "object") return "";
    const direct = (metadata as Record<string, unknown>).prompt;
    if (typeof direct === "string" && direct) return direct;
    return "";
  }, [metadata]);

  const sendToGenerate = () => {
    if (!item?.path) return;
    const key = item.kind === "video" ? "video_guide" : item.kind === "audio" ? "audio_guide" : imageSlot;
    generateUiStore.getState().queueAttachments([{ path: item.path, key, id: item.id, name: item.name }]);
    onClose();
    window.location.hash = "#/generate";
  };

  const sendToWorkflow = () => {
    if (!item?.path) return;
    useWorkflowUiStore.getState().queueMedia([{ path: item.path, kind: item.kind, name: item.name, id: item.id }]);
    onClose();
    window.location.hash = "#/workflow";
    jobsStore.getState().pushToast("info", `${item.name} queued to attach in Workflow`);
  };

  const handleSend = async () => {
    if (!item || !chosenSendTarget || sendBusy) return;
    setSendBusy(true);
    setSendError("");
    try {
      const res = await sendMediaTo(item.id, { plugin: chosenSendTarget.plugin, slot: chosenSendTarget.slot });
      setSendResult({ url: res.url, handoff_id: res.handoff_id });
    } catch (err) {
      setSendError(formatApiError(err, "Could not send media to that plugin."));
    } finally {
      setSendBusy(false);
    }
  };

  const selectedSlotLabel = slotLabel(imageSlot);

  return (
    <dialog ref={dialogRef} onKeyDown={cycleFocus} onCancel={onClose} className="lightbox-backdrop media-dialog" data-testid="media-lightbox" aria-modal="true" aria-label="Media lightbox" onClick={onClose}>
      <div className="lightbox-dialog card" onClick={(event) => event.stopPropagation()}>
        <header className="lightbox-head">
          <div className="lightbox-title">
            <h3>{item?.name || "Loading media…"}</h3>
            {item ? <span className="chip chip-muted">{kindLabel(item.kind)}</span> : null}
          </div>
          <button type="button" className="btn btn-xs btn-quiet" onClick={onClose} aria-label="Close lightbox" data-testid="lightbox-close">✕</button>
        </header>

        <div className="lightbox-body">
          <div className="lightbox-stage" data-testid="lightbox-stage">
            {!item ? (
              <p className="muted">{detailQuery.isLoading ? "Loading media…" : detailQuery.error ? formatApiError(detailQuery.error, "Could not load this media item.") : ""}</p>
            ) : item.kind === "video" ? (
              <video src={apiUrl(`media/${encodeURIComponent(item.id)}/file`)} controls autoPlay={false} />
            ) : item.kind === "audio" ? (
              <div className="lightbox-audio-wrap">
                <div className="lightbox-audio-art" aria-hidden="true">♪</div>
                <audio src={apiUrl(`media/${encodeURIComponent(item.id)}/file`)} controls />
              </div>
            ) : item.kind === "world" ? (
              <div className="lightbox-world-wrap">
                <p className="muted">World assets open in WanGP Worlds.</p>
                <a className="btn btn-primary" href="/" target="_blank" rel="noopener noreferrer">Open WanGP Worlds</a>
              </div>
            ) : (
              <img src={apiUrl(`media/${encodeURIComponent(item.id)}/file`)} alt={item.name} data-testid="lightbox-image" />
            )}
          </div>

          <aside className="lightbox-side">
            <section className="lightbox-section">
              <h4>Use in Generate</h4>
              {item?.kind === "image" ? (
                <label className="lightbox-field">
                  <span className="muted">Attach as</span>
                  <select className="pf-select" value={imageSlot} onChange={(e) => setImageSlot(e.target.value)} aria-label="Generate target slot">
                    {validImageSlots.map((key) => (
                      <option key={key} value={key}>{slotLabel(key)} ({key})</option>
                    ))}
                  </select>
                </label>
              ) : null}
              <div className="lightbox-actions-col">
                <button type="button" className="btn btn-primary btn-sm" disabled={!item?.path} onClick={sendToGenerate} data-testid="lightbox-to-generate">
                  {item?.kind === "image" ? `Use as ${selectedSlotLabel} in Generate` : "Send to Generate"}
                </button>
                <button type="button" className="btn btn-quiet btn-sm" disabled={!item?.path} onClick={sendToWorkflow} data-testid="lightbox-to-workflow">
                  Attach in Workflow
                </button>
              </div>
            </section>

            <section className="lightbox-section">
              <h4>Send to plugin</h4>
              {targetsQuery.isLoading ? <p className="muted">Loading plugins…</p> : null}
              {targetsQuery.error ? <p className="error-text" role="alert">{formatApiError(targetsQuery.error, "Could not load plugin targets.")}</p> : null}
              {!targetsQuery.isLoading && !targetsQuery.error && compatibleTargets.length === 0 ? (
                <p className="muted">No installed plugin accepts {kindLabel(item?.kind).toLowerCase()} files.</p>
              ) : null}
              {compatibleTargets.length > 0 ? (
                <>
                  <label className="lightbox-field">
                    <span className="muted">Destination</span>
                    <select
                      className="pf-select"
                      value={sendTargetIdx}
                      onChange={(e) => setSendTargetIdx(Number(e.target.value))}
                      data-testid="lightbox-sendto-select"
                      aria-label="Send to plugin target"
                    >
                      {compatibleTargets.map((target, idx) => (
                        <option key={`${target.plugin}-${target.slot}`} value={idx}>
                          {target.plugin_label} · {target.label || slotLabel(target.slot)}
                        </option>
                      ))}
                    </select>
                  </label>
                  <button type="button" className="btn btn-quiet btn-sm" disabled={sendBusy || !item} onClick={() => { void handleSend(); }} data-testid="lightbox-sendto-btn">
                    {sendBusy ? "Sending…" : chosenSendTarget ? `Send to ${chosenSendTarget.plugin_label}` : "Send"}
                  </button>
                </>
              ) : null}
              {sendError ? <p className="error-text" role="alert">{sendError}</p> : null}
              {sendResult ? (
                <div className="lightbox-sendto-result" data-testid="lightbox-sendto-result">
                  <p className="muted">Sent to {chosenSendTarget?.plugin_label || "the plugin"}.</p>
                  <a className="link" href={sendResult.url} target="_blank" rel="noopener noreferrer" data-testid="lightbox-sendto-link">Open in WanGP</a>
                </div>
              ) : null}
            </section>

            <section className="lightbox-section">
              <h4>Details</h4>
              {item ? (
                <dl className="kv lightbox-kv">
                  <dt>Size</dt>
                  <dd>{formatBytes(item.size)}</dd>
                  <dt>Modified</dt>
                  <dd>{item.mtime ? new Date(item.mtime * 1000).toLocaleString() : "—"}</dd>
                  {item.width ? <><dt>Width</dt><dd>{item.width} px</dd></> : null}
                  {item.height ? <><dt>Height</dt><dd>{item.height} px</dd></> : null}
                  {item.duration ? <><dt>Duration</dt><dd>{formatDuration(Number(item.duration))}</dd></> : null}
                </dl>
              ) : null}
              {metaPrompt ? <p className="lightbox-prompt">{metaPrompt}</p> : null}
              {metadata ? (
                <details className="lightbox-meta-details">
                  <summary>Raw metadata</summary>
                  <pre>{JSON.stringify(metadata, null, 2)}</pre>
                </details>
              ) : null}
            </section>
          </aside>
        </div>
      </div>
    </dialog>
  );
}
