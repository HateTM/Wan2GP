import type { MouseEvent, RefObject } from "react";

export interface WorkflowToolbarProps {
  currentName: string;
  currentSlug: string | null;
  dirty: boolean;
  busy: boolean;
  hasNodes: boolean;
  runActive: boolean;
  activeRunId: string | null;
  /** The last run stopped at a node: "Retry from failed node" continues it from there. */
  retryable: boolean;
  reuseCached: boolean;
  fileInputRef: RefObject<HTMLInputElement | null>;
  onNameChange: (name: string) => void;
  onSave: () => void;
  onSaveAsCopy: () => void;
  onNew: () => void;
  onOpenTemplates: () => void;
  onCollapseToMacro?: () => void;
  onValidate: () => void;
  onRun: () => void;
  onCancel: () => void;
  onRepeat: () => void;
  onRetry: () => void;
  onReuseCachedChange: (value: boolean) => void;
  onImportFile: (file: File) => void;
  onExportStudio: () => void;
  onExportComfy: () => void;
}

export function WorkflowToolbar({
  currentName,
  currentSlug,
  dirty,
  busy,
  hasNodes,
  runActive,
  activeRunId,
  retryable,
  reuseCached,
  fileInputRef,
  onNameChange,
  onSave,
  onSaveAsCopy,
  onNew,
  onOpenTemplates,
  onCollapseToMacro,
  onValidate,
  onRun,
  onCancel,
  onRepeat,
  onRetry,
  onReuseCachedChange,
  onImportFile,
  onExportStudio,
  onExportComfy,
}: WorkflowToolbarProps) {
  const isNewDraft = !currentSlug;
  const saveDisabled = busy || (!dirty && !isNewDraft);
  const dirtyLabel = dirty || isNewDraft ? (isNewDraft ? "Not saved yet" : "Unsaved changes") : "All changes saved";
  const closeMenu = (event: MouseEvent<HTMLButtonElement>) => {
    event.currentTarget.closest("details")?.removeAttribute("open");
  };

  return (
    <div className={`wf-toolbar${hasNodes ? "" : " wf-draft"}`} data-testid="workflow-toolbar">
      <input
        className="input wf-name-input"
        aria-label="Workflow name"
        value={currentName}
        onChange={(e) => onNameChange(e.target.value)}
      />
      <span
        className={`wf-dirty-state${dirty || isNewDraft ? " is-dirty" : ""}`}
        data-testid="workflow-dirty-state"
        data-dirty={dirty ? "true" : "false"}
        role="status"
      >
        {dirtyLabel}
      </span>
      <button
        type="button"
        className="btn btn-secondary btn-sm"
        data-testid="workflow-save"
        onClick={onSave}
        disabled={saveDisabled}
        title={dirty || isNewDraft ? "Save workflow (Ctrl+S)" : "No unsaved changes"}
      >
        Save
      </button>
      {hasNodes && <button type="button" className="btn btn-quiet btn-sm" onClick={onSaveAsCopy} disabled={busy}>
        Save copy
      </button>}
      <button type="button" className="btn btn-quiet btn-sm" onClick={onNew}>
        New
      </button>
      {hasNodes && <button type="button" className="btn btn-quiet btn-sm" data-testid="workflow-templates-btn" onClick={onOpenTemplates}>
        Templates
      </button>}
      <span className="spacer" />
      <button
        type="button"
        className="btn btn-primary btn-sm"
        data-testid="workflow-run"
        onClick={onRun}
        disabled={busy || runActive || !hasNodes}
        title={!hasNodes ? "Add a node or choose a template to start" : "Run workflow (Ctrl+Enter)"}
      >
        Run
      </button>
      {runActive && <button type="button" className="btn btn-secondary btn-sm" data-testid="workflow-cancel" onClick={onCancel}>
        Cancel
      </button>}
      <input
        ref={fileInputRef}
        type="file"
        accept=".json,application/json"
        style={{ display: "none" }}
        data-testid="workflow-import-input"
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) onImportFile(file);
          e.target.value = "";
        }}
      />
      <details className="wf-more" key={hasNodes ? "graph" : "draft"} data-testid="workflow-more">
        <summary className="btn btn-quiet btn-sm">More actions</summary>
        <div className="wf-more-menu" aria-label="More workflow actions">
          <button
            type="button"
            className="btn btn-quiet btn-sm"
            data-testid="workflow-validate"
            onClick={(e) => { closeMenu(e); onValidate(); }}
          >
            Validate
          </button>
          {hasNodes && (
            <button
              type="button"
              className="btn btn-quiet btn-sm"
              onClick={(e) => { closeMenu(e); onSaveAsCopy(); }}
              disabled={busy}
            >
              Save copy
            </button>
          )}
          {hasNodes && onCollapseToMacro ? (
            <button
              type="button"
              className="btn btn-quiet btn-sm"
              data-testid="workflow-collapse-macro"
              title="Collapse the selected nodes into one reusable macro node with typed ports"
              onClick={(e) => { closeMenu(e); onCollapseToMacro(); }}
            >
              Collapse to macro
            </button>
          ) : null}
          {(hasNodes || activeRunId) && (
            <>
              <button
                type="button"
                className="btn btn-quiet btn-sm"
                data-testid="workflow-repeat"
                onClick={(e) => { closeMenu(e); onRepeat(); }}
                disabled={!activeRunId || runActive || busy}
                title="Run the workflow again with its current settings"
              >
                Run again
              </button>
              <button
                type="button"
                className="btn btn-quiet btn-sm"
                data-testid="workflow-retry-failed"
                onClick={(e) => { closeMenu(e); onRetry(); }}
                disabled={!retryable || runActive || busy}
                title="Run the last run again from the node it stopped at, keeping the outputs of the nodes it completed"
              >
                Retry from failed node
              </button>
            </>
          )}
          {hasNodes && (
            <label
              className="wf-reuse-toggle"
              title="Take the output of an unchanged node from an earlier run instead of running it again. Nodes with a random seed always run."
            >
              <input
                type="checkbox"
                data-testid="workflow-reuse-cached"
                checked={reuseCached}
                disabled={runActive}
                onChange={(e) => onReuseCachedChange(e.target.checked)}
              />
              Use cached outputs
            </label>
          )}
          <div className="wf-more-sep" role="separator" />
          <button
            type="button"
            className="btn btn-quiet btn-sm"
            data-testid="workflow-import-btn"
            onClick={(e) => { closeMenu(e); fileInputRef.current?.click(); }}
          >
            Import JSON
          </button>
          <button
            type="button"
            className="btn btn-quiet btn-sm"
            data-testid="workflow-export-studio"
            onClick={(e) => { closeMenu(e); onExportStudio(); }}
          >
            Export Studio
          </button>
          <button
            type="button"
            className="btn btn-quiet btn-sm"
            data-testid="workflow-export-comfy"
            onClick={(e) => { closeMenu(e); onExportComfy(); }}
            title={currentSlug ? "Export saved workflow as ComfyUI UI JSON" : "Save workflow first to export ComfyUI"}
          >
            Export ComfyUI
          </button>
        </div>
      </details>
    </div>
  );
}
