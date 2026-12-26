import { useId, useRef } from "react";
import { ModalDialog } from "./ModalDialog";

export function HelpDialog({ onClose }: { onClose: () => void }) {
  const titleId = useId();
  const closeRef = useRef<HTMLButtonElement>(null);
  return (
    <ModalDialog
      className="lightbox-backdrop help-backdrop"
      ariaLabelledBy={titleId}
      onClose={onClose}
      initialFocusRef={closeRef}
    >
      <div className="card help-dialog" data-testid="help-dialog">
        <header className="lightbox-head">
          <h2 id={titleId}>How Cockpit works</h2>
          <button
            ref={closeRef}
            type="button"
            className="btn btn-xs btn-quiet"
            aria-label="Close help"
            onClick={onClose}
          >
            ✕
          </button>
        </header>
        <div className="help-dialog-body">
          <section>
            <h3>Start here</h3>
            <p>
              Generate runs one model with the settings on the page. Workflow chains nodes (prompt, image, video,
              postprocess) into a repeatable pipeline. Results from both land in Media Center.
            </p>
          </section>
          <section>
            <h3>Drafts and runs</h3>
            <p>
              Generate keeps your settings and prompt as a local draft in this browser tab, so switching to Media
              Center or Workflow and coming back restores them. Use “Reset all to defaults” to start clean.
            </p>
            <p>
              Workflow warns before replacing or leaving a workflow with unsaved changes. Deleting a node, saved
              workflow or block asks first, and a removed node can be restored from the notice that appears.
            </p>
          </section>
          <section>
            <h3>Keyboard shortcuts</h3>
            <dl className="kv help-shortcuts">
              <dt><kbd>Ctrl</kbd> + <kbd>K</kbd></dt>
              <dd>Search screens and actions</dd>
              <dt><kbd>Ctrl</kbd> + <kbd>Enter</kbd></dt>
              <dd>Apply Advanced JSON (Generate) or run the workflow (Workflow)</dd>
              <dt><kbd>Ctrl</kbd> + <kbd>S</kbd></dt>
              <dd>Save the workflow</dd>
              <dt><kbd>Delete</kbd></dt>
              <dd>Delete the selected node in Workflow (with undo)</dd>
              <dt><kbd>Esc</kbd></dt>
              <dd>Close menus, dialogs and popovers</dd>
            </dl>
          </section>
          <section>
            <h3>Words on screen</h3>
            <dl className="kv help-glossary">
              <dt>Inherited</dt>
              <dd>A value supplied by the connected node instead of typed here.</dd>
              <dt>Cached</dt>
              <dd>This step already ran with the same inputs, so the next run can reuse its result.</dd>
              <dt>Files ready / Partially downloaded</dt>
              <dd>Whether a model’s required files are fully present on disk.</dd>
            </dl>
          </section>
        </div>
      </div>
    </ModalDialog>
  );
}
