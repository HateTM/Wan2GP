import { useEffect, useMemo, useRef, useSyncExternalStore } from "react";
import { uploadMediaFile } from "../../api/media";
import { formatApiError, formatBytes } from "../../utils/format";
import { UploadQueue, type UploadItem } from "./uploadQueue";

export interface UploadCenterProps {
  onDrained: () => void;
  queueRef?: React.MutableRefObject<UploadQueue | null>;
}

const STATUS_TEXT: Record<UploadItem["status"], string> = {
  pending: "Queued",
  uploading: "Uploading",
  done: "Uploaded",
  error: "Failed",
  cancelled: "Cancelled",
};

export function UploadCenter({ onDrained, queueRef }: UploadCenterProps) {
  const onDrainedRef = useRef(onDrained);
  onDrainedRef.current = onDrained;
  const inputRef = useRef<HTMLInputElement>(null);

  const queue = useMemo(
    () =>
      new UploadQueue({
        concurrency: 2,
        executor: (file, onProgress, signal) => uploadMediaFile(file, onProgress, signal),
        onDrain: () => onDrainedRef.current(),
      }),
    [],
  );
  useEffect(() => {
    if (queueRef) queueRef.current = queue;
    return () => queue.dispose();
  }, [queue, queueRef]);

  const items = useSyncExternalStore(queue.subscribe, queue.getSnapshot);

  return (
    <section className="card upload-center" data-testid="upload-center">
      <div className="upload-center-head">
        <h3>Upload Center</h3>
        <div className="upload-center-actions">
          {items.length > 0 ? (
            <span className="muted">{items.filter((i) => i.status === "uploading" || i.status === "pending").length} active · max 2 parallel</span>
          ) : (
            <span className="muted">Max 2 parallel uploads · 512 MiB cap · preflight validation</span>
          )}
          <button type="button" className="btn btn-xs btn-primary" onClick={() => inputRef.current?.click()} data-testid="upload-pick-files">
            Upload files
          </button>
          {items.length > 0 ? (
            <button type="button" className="btn btn-xs btn-quiet" onClick={() => queue.clearFinished()} data-testid="upload-clear-finished">
              Clear finished
            </button>
          ) : null}
          <input
            ref={inputRef}
            type="file"
            hidden
            multiple
            accept="image/*,video/*,audio/*,.gif,.mp3,.wav,.mp4"
            data-testid="upload-center-input"
            onChange={(event) => {
              if (event.target.files && event.target.files.length) queue.enqueue(event.target.files);
              event.target.value = "";
            }}
          />
        </div>
      </div>
      <ul className="upload-list">
        {items.map((item) => (
          <li key={item.id} className={`upload-row upload-${item.status}`} data-upload-id={item.id} data-upload-status={item.status} data-testid="upload-row">
            <div className="upload-row-info">
              <strong title={item.name}>{item.name}</strong>
              <span className="muted">{formatBytes(item.size)}</span>
            </div>
            <div className="upload-progress" role="progressbar" aria-label="Upload progress" aria-valuenow={item.progress} aria-valuemin={0} aria-valuemax={100}>
              <div className="upload-progress-fill" style={{ width: `${item.progress}%` }} />
            </div>
            <div className="upload-row-meta">
              <span className="upload-status-text" data-upload-progress={item.progress}>
                {item.status === "uploading" ? `Uploading ${item.progress}%` : item.error ? formatApiError(item.error, "Upload failed.") : STATUS_TEXT[item.status]}
              </span>
              <span className="upload-row-buttons">
                {(item.status === "uploading" || item.status === "pending") ? (
                  <button type="button" className="btn btn-xs btn-quiet" onClick={() => queue.cancel(item.id)} data-action="cancel-upload">
                    Cancel
                  </button>
                ) : null}
                {(item.status === "error" || item.status === "cancelled") ? (
                  <button type="button" className="btn btn-xs btn-quiet" onClick={() => queue.retry(item.id)} data-action="retry-upload">
                    Retry
                  </button>
                ) : null}
              </span>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
