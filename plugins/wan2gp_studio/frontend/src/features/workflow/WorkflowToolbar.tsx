import type { RefObject } from "react";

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
  return (
    <div className={`wf-toolbar${hasNodes ? "" : " wf-draft"}`}>
      <input
        className="input wf-name-input"
        aria-label="Workflow name"
        value={currentName}
        onChange={(e) => onNameChange(e.target.value)}
      />
      <button type="button" className={`btn ${hasNodes ? "btn-primary" : "btn-secondary"} btn-sm`} data-testid="workflow-save" onClick={onSave} disabled={busy}>
        Save
      </button>
      {hasNodes && <button type="button" className="btn btn-secondary btn-sm" onClick={onSaveAsCopy} disabled={busy}>
        Save copy
      </button>}
      <button type="button" className="btn btn-quiet btn-sm" onClick={onNew}>
        New
      </button>
      {hasNodes && <button type="button" className="btn btn-secondary btn-sm" data-testid="workflow-templates-btn" onClick={onOpenTemplates}>
        Templates
      </button>}
      {hasNodes && onCollapseToMacro ? (
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          data-testid="workflow-collapse-macro"
          title="Collapse the selected nodes into one reusable macro node with typed ports"
          onClick={onCollapseToMacro}
        >
          Collapse to macro
        </button>
      ) : null}
      <span className="spacer" />
      {hasNodes && <label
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
        Reuse cached outputs
      </label>}
      <button type="button" className="btn btn-secondary btn-sm" data-testid="workflow-validate" onClick={onValidate}>
        Validate
      </button>
      <button
        type="button"
        className="btn btn-primary btn-sm"
        data-testid="workflow-run"
        onClick={onRun}
        disabled={busy || runActive || !hasNodes}
        title={!hasNodes ? "Add a node or choose a template to start" : undefined}
      >
        Run
      </button>
      {(hasNodes || runActive) && <button type="button" className="btn btn-secondary btn-sm" data-testid="workflow-cancel" onClick={onCancel} disabled={!runActive}>
        Cancel
      </button>}
      {(hasNodes || activeRunId) && <>
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          data-testid="workflow-repeat"
          onClick={onRepeat}
          disabled={!activeRunId || runActive || busy}
        >
          Repeat
        </button>
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          data-testid="workflow-retry-failed"
          onClick={onRetry}
          disabled={!retryable || runActive || busy}
          title="Run the last run again from the node it stopped at, keeping the outputs of the nodes it completed"
        >
          Retry from failed node
        </button>
      </>}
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
      <details className="wf-files" key={hasNodes ? "graph" : "draft"} open={hasNodes}>
        <summary className="btn btn-quiet btn-sm">File actions</summary>
        <div className="wf-file-actions">
          <button type="button" className="btn btn-quiet btn-sm" data-testid="workflow-import-btn" onClick={() => fileInputRef.current?.click()}>
            Import JSON
          </button>
          <button type="button" className="btn btn-quiet btn-sm" data-testid="workflow-export-studio" onClick={onExportStudio}>
            Export Studio
          </button>
          <button
            type="button"
            className="btn btn-quiet btn-sm"
            data-testid="workflow-export-comfy"
            onClick={onExportComfy}
            title={currentSlug ? "Export saved workflow as ComfyUI UI JSON" : "Save workflow first to export ComfyUI"}
          >
            Export ComfyUI
          </button>
        </div>
      </details>
    </div>
  );
}
