import { useEffect, useRef, useState } from "react";
import { cancelJob } from "../../api/jobs";
import {
  isActiveStatus,
  selectActiveCount,
  useJobsStore,
  type TrackedJob,
} from "./jobsManager";

export function statusLabel(status: string): string {
  const map: Record<string, string> = {
    queued: "Queued",
    running: "Running",
    completed: "Completed",
    failed: "Failed",
    cancelled: "Cancelled",
    submitting: "Submitting",
  };
  return map[status] || status;
}

export function JobMiniCard({ job, onOpenQueue }: { job: TrackedJob; onOpenQueue?: () => void }) {
  const [cancelBusy, setCancelBusy] = useState(false);
  const [cancelNote, setCancelNote] = useState("");
  const active = isActiveStatus(job.status);

  const handleCancel = async () => {
    if (cancelBusy) return;
    setCancelBusy(true);
    setCancelNote("");
    try {
      await cancelJob(job.id);
      setCancelNote("Cancellation requested");
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      setCancelNote(message.includes("not been admitted") ? "Waiting for admission by WanGP…" : message);
    } finally {
      setCancelBusy(false);
    }
  };

  return (
    <div className={`job-mini-card status-${job.status}`} data-job-id={job.id} data-job-status={job.status} data-testid="job-mini-card">
      <div className="job-mini-top">
        <strong className="job-mini-name" title={job.modelType}>{job.modelType || "Generation"}</strong>
        <span className={`job-status-badge status-${job.status}`}>{statusLabel(job.status)}</span>
      </div>
      <div className="job-progress-track" role="progressbar" aria-label="Generation progress" aria-valuenow={Math.round(job.progress)} aria-valuemin={0} aria-valuemax={100}>
        <div className="job-progress-fill" style={{ width: `${Math.max(0, Math.min(100, job.progress))}%` }} />
      </div>
      <div className="job-mini-meta">
        <span className="job-phase">{job.phase || job.message || job.status}</span>
        <span className="job-pct">{Math.round(job.progress)}%</span>
      </div>
      {job.message && job.message !== job.phase ? <p className="job-mini-message muted">{job.message}</p> : null}
      {job.errors.length > 0 ? <p className="job-mini-error error-text">{job.errors[0]}</p> : null}
      {job.status === "completed" && job.generatedFiles.length > 0 ? (
        <p className="job-mini-output muted">{job.generatedFiles.length} output file(s) · {job.generatedFiles[0].split(/[\\/]/).pop()}</p>
      ) : null}
      <div className="job-mini-actions">
        {active ? (
          <button type="button" className="btn btn-xs btn-quiet" disabled={cancelBusy} onClick={handleCancel} data-action="cancel-job">
            {cancelBusy ? "Cancelling…" : "Cancel"}
          </button>
        ) : null}
        {onOpenQueue ? (
          <button type="button" className="btn btn-xs btn-quiet" onClick={onOpenQueue}>Open Queue</button>
        ) : null}
        {cancelNote ? <span className="job-cancel-note">{cancelNote}</span> : null}
      </div>
    </div>
  );
}

export function ActiveJobsChip() {
  const activeCount = useJobsStore(selectActiveCount);
  const jobs = useJobsStore((state) => state.jobs);
  const order = useJobsStore((state) => state.order);
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onPointer = (event: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) setOpen(false);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const recent = order.slice(0, 8);

  return (
    <div className="active-jobs-wrap" ref={rootRef}>
      <button
        type="button"
        className={`active-jobs-chip${activeCount > 0 ? " has-active" : ""}`}
        aria-expanded={open}
        data-testid="active-jobs-chip"
        onClick={() => setOpen((value) => !value)}
        title="Cockpit generation jobs and live queue status"
      >
        <i className={activeCount > 0 ? "dot-ok pulse-dot" : "dot-neutral"} />
        Jobs <strong data-testid="active-jobs-count">{activeCount}</strong>
      </button>
      {open ? (
        <div className="active-jobs-pop card" role="dialog" aria-label="Cockpit jobs">
          <div className="active-jobs-pop-head">
            <strong>Cockpit jobs</strong>
            <button type="button" className="btn btn-xs btn-quiet" onClick={() => { window.location.hash = "#/queue"; setOpen(false); }}>
              Open Queue →
            </button>
          </div>
          {recent.length === 0 ? (
            <p className="muted jobs-empty-note">No jobs submitted in this browser tab yet.</p>
          ) : (
            <div className="active-jobs-list">
              {recent.map((id) => jobs[id] ? <JobMiniCard key={id} job={jobs[id]} /> : null)}
            </div>
          )}
        </div>
      ) : null}
    </div>
  );
}

export function ToastRegion() {
  const toasts = useJobsStore((state) => state.toasts);
  const dismiss = useJobsStore((state) => state.dismissToast);
  if (toasts.length === 0) return null;
  return (
    <div className="toast-region" aria-live="polite" data-testid="toast-region">
      {toasts.map((toast) => (
        <div key={toast.id} className={`toast toast-${toast.kind}`} data-toast-kind={toast.kind} role="status">
          <span className="toast-text">{toast.message}</span>
          <button type="button" className="toast-close" aria-label="Dismiss notification" onClick={() => dismiss(toast.id)}>
            ✕
          </button>
        </div>
      ))}
    </div>
  );
}
