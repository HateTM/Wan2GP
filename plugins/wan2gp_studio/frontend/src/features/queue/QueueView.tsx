import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { apiUrl } from "../../api/client";
import { cancelTask, getTaskGraph, listTasks, repeatTask } from "../../api/jobs";
import type { TaskItem } from "../../api/types";
import { isDocumentVisible } from "../../app/visiblePolling";
import { ConfirmDialog } from "../../components/ModalDialog";
import { formatApiError, formatCount, humanizeKey } from "../../utils/format";
import { isActiveStatus, jobSubscriptions, jobsStore, selectActiveCount, useJobsStore } from "./jobsManager";
import { statusLabel } from "./JobMonitor";
import { useMediaUiStore } from "../media/mediaUiStore";
import { useWorkflowUiStore } from "../workflow/workflowUiStore";
import "./queue.css";

const TASKS_KEY = ["queue", "tasks"] as const;
type FilterId = "all" | "active" | "completed" | "failed";
const FILTERS: FilterId[] = ["all", "active", "completed", "failed"];
const FILTER_LABELS: Record<FilterId, string> = {
  all: "All",
  active: "Active",
  completed: "Completed",
  failed: "Failed",
};

function phaseLabel(phase: string): string {
  return humanizeKey(phase.replace(/_/g, " "));
}

function taskStatusText(task: Pick<TaskItem, "phase" | "message">): string {
  const message = task.message?.trim() || "";
  if (!task.phase) return message || "Waiting for details";
  const phase = phaseLabel(task.phase);
  if (!message || message.toLowerCase() === task.phase.toLowerCase() || message.toLowerCase() === phase.toLowerCase()) {
    return phase;
  }
  return `${phase} · ${message}`;
}

export function QueueTasksPoller({ activeOnScreen }: { activeOnScreen: boolean }) {
  const queryClient = useQueryClient();
  const activeCount = useJobsStore(selectActiveCount);

  const query = useQuery({
    queryKey: TASKS_KEY,
    queryFn: () => listTasks(true),
    staleTime: 1000,
    gcTime: 60_000,
    refetchInterval: () => {
      if (!isDocumentVisible()) return false;
      return activeOnScreen || selectActiveCount(jobsStore.getState()) > 0 ? 5000 : false;
    },
    refetchIntervalInBackground: false,
  });

  // Keep serverActiveCount in the shared jobs store synced with /api/tasks.
  useEffect(() => {
    if (!query.data) return;
    const active = query.data.filter((t) => isActiveStatus(t.status)).length;
    jobsStore.getState().setServerActiveCount(active);
  }, [query.data]);

  // Immediate refresh whenever the Queue screen becomes active.
  useEffect(() => {
    if (activeOnScreen) void query.refetch();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeOnScreen]);

  // Immediate refetch on visibilitychange -> visible when polling should run.
  useEffect(() => {
    const onVisibility = () => {
      if (isDocumentVisible() && (activeOnScreen || selectActiveCount(jobsStore.getState()) > 0)) {
        void queryClient.invalidateQueries({ queryKey: TASKS_KEY });
      }
    };
    document.addEventListener("visibilitychange", onVisibility);
    return () => document.removeEventListener("visibilitychange", onVisibility);
  }, [activeOnScreen, queryClient, activeCount]);

  return null;
}

export function QueueView() {
  const queryClient = useQueryClient();
  const [filter, setFilter] = useState<FilterId>("all");
  const [busyIds, setBusyIds] = useState<Set<string>>(new Set());
  const [cancelTarget, setCancelTarget] = useState<TaskItem | null>(null);
  const tabRefs = useRef<Record<string, HTMLButtonElement | null>>({});
  const openLightbox = useMediaUiStore((s) => s.openLightbox);

  // Data is owned and refreshed by QueueTasksPoller; this observer only reads cache.
  const query = useQuery({
    queryKey: TASKS_KEY,
    queryFn: () => listTasks(true),
    enabled: false,
  });

  const tasks = useMemo(() => (Array.isArray(query.data) ? query.data : []), [query.data]);
  const filtered = useMemo(() => {
    switch (filter) {
      case "active":
        return tasks.filter((t) => isActiveStatus(t.status));
      case "completed":
        return tasks.filter((t) => t.status === "completed");
      case "failed":
        return tasks.filter((t) => t.status === "failed");
      default:
        return tasks;
    }
  }, [tasks, filter]);

  const setBusy = (id: string, value: boolean) => {
    setBusyIds((prev) => {
      const next = new Set(prev);
      if (value) next.add(id);
      else next.delete(id);
      return next;
    });
  };

  const handleCancel = async (task: TaskItem) => {
    if (busyIds.has(task.id)) return;
    setCancelTarget(null);
    setBusy(task.id, true);
    try {
      await cancelTask(task);
      await queryClient.invalidateQueries({ queryKey: TASKS_KEY });
    } catch (err) {
      jobsStore.getState().pushToast("error", formatApiError(err, "Could not cancel this job."));
    } finally {
      setBusy(task.id, false);
    }
  };

  const handleRepeat = async (task: TaskItem) => {
    if (busyIds.has(task.id)) return;
    setBusy(task.id, true);
    try {
      const res = await repeatTask(task);
      const newId = res?.job_id;
      if (newId && task.kind === "generation") jobSubscriptions.startTracked(newId, task.name);
      await queryClient.invalidateQueries({ queryKey: TASKS_KEY });
      jobsStore.getState().pushToast("info", `Re-running ${task.name || "this job"}`);
    } catch (err) {
      jobsStore.getState().pushToast("error", formatApiError(err, "Could not run this job again."));
    } finally {
      setBusy(task.id, false);
    }
  };

  const handleShowGraph = async (task: TaskItem) => {
    try {
      const graph = await getTaskGraph(task.id);
      useWorkflowUiStore.getState().requestOpenGraph(graph, task.id);
      window.location.hash = "#/workflow";
    } catch (err) {
      jobsStore.getState().pushToast("error", formatApiError(err, "Could not load the workflow for this job."));
    }
  };

  const onTabKeyDown = (event: KeyboardEvent<HTMLButtonElement>, current: FilterId) => {
    const index = FILTERS.indexOf(current);
    let nextIndex = index;
    if (event.key === "ArrowRight") nextIndex = (index + 1) % FILTERS.length;
    else if (event.key === "ArrowLeft") nextIndex = (index - 1 + FILTERS.length) % FILTERS.length;
    else if (event.key === "Home") nextIndex = 0;
    else if (event.key === "End") nextIndex = FILTERS.length - 1;
    else return;
    event.preventDefault();
    const next = FILTERS[nextIndex];
    setFilter(next);
    tabRefs.current[next]?.focus();
  };

  const activeTotal = tasks.filter((t) => isActiveStatus(t.status)).length;

  return (
    <div className="queue-page" data-testid="queue-view">
      <div className="gen-page-head">
        <div>
          <h2>Queue</h2>
          <p className="muted">
            Jobs from Generate and Workflow · {formatCount(activeTotal, "active job")} · updates automatically while visible.
          </p>
        </div>
      </div>

      <div className="queue-filters" role="tablist" aria-label="Task filter">
        {FILTERS.map((f) => (
          <button
            key={f}
            ref={(el) => { tabRefs.current[f] = el; }}
            id={`queue-tab-${f}`}
            type="button"
            role="tab"
            aria-selected={filter === f}
            aria-controls="queue-task-panel"
            tabIndex={filter === f ? 0 : -1}
            className={`preview-tab${filter === f ? " selected" : ""}`}
            data-filter={f}
            onClick={() => setFilter(f)}
            onKeyDown={(event) => onTabKeyDown(event, f)}
          >
            {FILTER_LABELS[f]}
          </button>
        ))}
      </div>

      <div id="queue-task-panel" role="tabpanel" aria-labelledby={`queue-tab-${filter}`}>
        {query.error ? <p className="error-text" role="alert">{formatApiError(query.error, "Could not load jobs.")}</p> : null}
        <div className="queue-task-list">
          {filtered.map((task) => {
            const firstMedia = task.media?.[0];
            const isActive = isActiveStatus(task.status);
            const busy = busyIds.has(task.id);
            const canCancel = isActive && (task.kind === "generation" || task.engine === "studio-native");
            const kindText = task.kind === "workflow" ? "Workflow" : task.kind === "generation" ? "Generation" : humanizeKey(task.kind);
            return (
              <article key={task.id} className={`card queue-task-card status-${task.status}`} data-task-id={task.id} data-status={task.status} data-testid="queue-task-card">
                <div className="queue-task-thumb">
                  {firstMedia?.id ? (
                    <button type="button" className="queue-open" aria-label={`Open ${firstMedia.name || task.name}`} onClick={() => openLightbox(firstMedia.id)}>
                      <img
                        src={apiUrl(`media/${encodeURIComponent(firstMedia.id)}/thumbnail`)}
                        alt=""
                        loading="lazy"
                      />
                    </button>
                  ) : (
                    <span aria-hidden="true">{task.kind === "workflow" ? "◇" : "▣"}</span>
                  )}
                </div>
                <div className="queue-task-main">
                  <div className="queue-task-top">
                    <strong>{task.name}</strong>
                    <span className="chip chip-muted">{kindText}</span>
                    {task.engine ? <span className="chip chip-muted" title={task.engine}>{humanizeKey(task.engine)}</span> : null}
                    <span className={`job-status-badge status-${task.status}`}>{statusLabel(task.status)}</span>
                  </div>
                  <div className="job-progress-track" role="progressbar" aria-label={`Progress: ${task.name}`} aria-valuenow={Math.round(task.progress)} aria-valuemin={0} aria-valuemax={100}>
                    <div className="job-progress-fill" style={{ width: `${Math.max(0, Math.min(100, task.progress))}%` }} />
                  </div>
                  <div className="queue-task-meta">
                    <span>{taskStatusText(task)}</span>
                    <span>{Math.round(task.progress)}%</span>
                    <span className="muted">{new Date((task.created_at || 0) * 1000).toLocaleTimeString()}</span>
                  </div>
                  {task.errors?.length ? <p className="error-text queue-task-error" role="alert">{task.errors[0]}</p> : null}
                </div>
                <div className="queue-task-actions">
                  {canCancel ? (
                    <button type="button" className="btn btn-xs btn-quiet" disabled={busy} onClick={() => setCancelTarget(task)} data-action="task-cancel">
                      {busy ? "Cancelling…" : "Cancel job"}
                    </button>
                  ) : null}
                  <button type="button" className="btn btn-xs btn-quiet" disabled={busy || isActive} onClick={() => { void handleRepeat(task); }} data-action="task-repeat">
                    {busy ? "Starting…" : "Run again"}
                  </button>
                  {task.has_graph ? (
                    <button type="button" className="btn btn-xs btn-quiet" onClick={() => { void handleShowGraph(task); }} data-action="task-show-graph">
                      Show graph in Workflow
                    </button>
                  ) : null}
                </div>
              </article>
            );
          })}
          {!filtered.length ? (
            <section className="card placeholder-card">
              {filter === "all" ? (
                <>
                  <p className="muted">No jobs yet. Start one from Generate or Workflow.</p>
                  <a className="link" href="#/generate">Generate</a> · <a className="link" href="#/workflow">Workflow</a>
                </>
              ) : <p className="muted">No jobs in this view yet.</p>}
            </section>
          ) : null}
        </div>
      </div>

      {cancelTarget ? (
        <ConfirmDialog
          title="Cancel this job?"
          description={`Stop "${cancelTarget.name}"? Partial progress may be lost.`}
          confirmLabel="Cancel job"
          cancelLabel="Keep running"
          danger
          busy={busyIds.has(cancelTarget.id)}
          onConfirm={() => { void handleCancel(cancelTarget); }}
          onCancel={() => setCancelTarget(null)}
        />
      ) : null}
    </div>
  );
}
