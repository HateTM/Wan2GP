import { useLayoutEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import type { CatalogModelEntry, GraphTemplateEntry } from "../../api/graphs";
import { ALL_CATEGORIES, groupTemplates, matchesTemplate, templateModelNames, templateSummary } from "./workflowTemplates";

export interface WorkflowTemplatePickerProps {
  templates: GraphTemplateEntry[];
  models: CatalogModelEntry[];
  /** The canvas holds nodes: picking a template replaces them. */
  replacesCanvas: boolean;
  onClose: () => void;
  onPick: (template: GraphTemplateEntry) => void;
}

/** One-click starter picker: every template the server adapted to the installed models, ready ones first. */
export function WorkflowTemplatePicker({ templates, models, replacesCanvas, onClose, onPick }: WorkflowTemplatePickerProps) {
  const groups = useMemo(() => groupTemplates(templates), [templates]);
  const [category, setCategory] = useState(ALL_CATEGORIES);
  const [query, setQuery] = useState("");
  const visible = useMemo(
    () => templates.filter((t) => matchesTemplate(t, query, category)),
    [templates, query, category],
  );

  const dialogRef = useRef<HTMLDialogElement>(null);
  const searchRef = useRef<HTMLInputElement>(null);
  useLayoutEffect(() => {
    const dialog = dialogRef.current!;
    const opener = document.activeElement;
    dialog.showModal();
    searchRef.current?.focus();
    return () => {
      dialog.close();
      if (opener instanceof HTMLElement && opener.isConnected) opener.focus();
    };
  }, []);

  function cycleFocus(event: KeyboardEvent<HTMLDialogElement>) {
    if (event.key !== "Tab") return;
    const controls = Array.from(event.currentTarget.querySelectorAll<HTMLElement>(
      "button:enabled, input:enabled, select:enabled, textarea:enabled, a[href], [tabindex]:not([tabindex='-1'])",
    )).filter((control) => control.getClientRects().length > 0);
    const first = controls[0];
    const last = controls.at(-1);
    if (event.shiftKey ? document.activeElement === first : document.activeElement === last) {
      event.preventDefault();
      (event.shiftKey ? last : first)?.focus();
    }
  }

  return (
    <dialog
      ref={dialogRef}
      className="lightbox-backdrop wf-template-backdrop"
      aria-modal="true"
      aria-label="Start from a template"
      onCancel={onClose}
      onKeyDown={cycleFocus}
      onClick={onClose}
    >
      <div className="wf-template-dialog card" onClick={(event) => event.stopPropagation()} data-testid="workflow-template-picker">
        <header className="lightbox-head">
          <h3>Start from a template</h3>
          <button type="button" className="btn btn-xs btn-quiet" onClick={onClose} aria-label="Close templates">✕</button>
        </header>
        <div className="wf-template-filters">
          <div className="wf-template-tabs" role="group" aria-label="Template category">
            {[{ category: ALL_CATEGORIES, label: "All" }, ...groups].map((group) => (
              <button
                key={group.category}
                type="button"
                aria-pressed={category === group.category}
                className={`btn btn-sm ${category === group.category ? "btn-primary" : "btn-quiet"}`}
                data-testid={`workflow-template-tab-${group.category}`}
                onClick={() => setCategory(group.category)}
              >
                {group.label}
              </button>
            ))}
          </div>
          <input
            ref={searchRef}
            className="input"
            type="search"
            placeholder="Search templates…"
            aria-label="Search templates"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            data-testid="workflow-template-search"
          />
        </div>
        {replacesCanvas ? (
          <p className="muted wf-template-warning" data-testid="workflow-template-replaces">
            Using a template replaces the nodes on the canvas. Save the current workflow first to keep it.
          </p>
        ) : null}
        <div className="wf-template-grid">
          {visible.map((template) => {
            const ready = template.ready ?? true;
            const modelNames = templateModelNames(template, models);
            return (
              <button
                key={template.id}
                type="button"
                className={`wf-template-card${ready ? "" : " not-ready"}`}
                data-testid="workflow-template-card"
                data-template-id={template.id}
                data-ready={ready ? "true" : "false"}
                onClick={() => onPick(template)}
              >
                <strong>{template.name}</strong>
                {template.description ? <span className="wf-template-desc">{template.description}</span> : null}
                <span className="wf-template-steps">{templateSummary(template)}</span>
                {modelNames.length ? <small className="wf-template-models">{modelNames.join(" · ")}</small> : null}
                {!ready ? (
                  <span className="wf-template-missing">
                    Not ready: {(template.missing ?? []).join("; ") || "models not installed"}
                  </span>
                ) : null}
                {template.notes?.length ? <small className="muted">{template.notes.join(" ")}</small> : null}
              </button>
            );
          })}
          {!visible.length ? <p className="muted" data-testid="workflow-template-empty">No template matches.</p> : null}
        </div>
        <footer className="lightbox-head">
          <span className="muted">
            Showing {visible.length} of {templates.length} templates · using models installed in WanGP
          </span>
          <button type="button" className="btn btn-secondary btn-sm" onClick={onClose}>Cancel</button>
        </footer>
      </div>
    </dialog>
  );
}

/** The call to action over an empty canvas. */
export function WorkflowEmptyState({ onOpen, onAddNode }: { onOpen: () => void; onAddNode: () => void }) {
  return (
    <div className="wf-empty-state" data-testid="workflow-empty-state">
      <strong>Start a workflow</strong>
      <p className="muted">Pick a ready-made template, or build one node at a time.</p>
      <div className="wf-empty-actions">
        <button type="button" className="btn btn-primary btn-sm" data-testid="workflow-empty-templates" onClick={onOpen}>
          Start from a template
        </button>
        <button type="button" className="btn btn-secondary btn-sm" data-testid="workflow-empty-add-node" onClick={onAddNode}>
          Add a node
        </button>
      </div>
    </div>
  );
}
