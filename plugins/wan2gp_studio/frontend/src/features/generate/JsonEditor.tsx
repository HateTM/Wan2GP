import { useLayoutEffect, useRef, useState } from "react";
import { isPlainObject } from "../parameters/schemaAdapter";

export interface JsonEditorProps {
  settings: Record<string, unknown>;
  modelType: string;
  unknownKeys: string[];
  onApply: (next: Record<string, unknown>) => void;
}

export function JsonEditor({ settings, modelType, unknownKeys, onApply }: JsonEditorProps) {
  const [text, setText] = useState(() => JSON.stringify(settings, null, 2));
  const [dirty, setDirty] = useState(false);
  const [externalPending, setExternalPending] = useState(false);
  const [error, setError] = useState("");
  const focusedRef = useRef(false);
  const dirtyRef = useRef(false);
  const textRef = useRef(text);
  textRef.current = text;

  useLayoutEffect(() => {
    // Protect unsaved focused edits from being overwritten by form changes.
    if (focusedRef.current && dirtyRef.current) {
      setExternalPending(true);
      return;
    }
    const next = JSON.stringify(settings, null, 2);
    setText(next);
    setDirty(false);
    dirtyRef.current = false;
    setExternalPending(false);
    setError("");
  }, [settings]);

  const applyNow = (candidate: string): boolean => {
    let parsed: unknown;
    try {
      parsed = JSON.parse(candidate || "{}");
    } catch (err) {
      setError(`Invalid JSON: ${(err as Error).message}`);
      return false;
    }
    if (!isPlainObject(parsed)) {
      setError("Settings must be a JSON object.");
      return false;
    }
    if (parsed.model_type && String(parsed.model_type) !== modelType) {
      setError(`This object targets ${parsed.model_type}; pick that model from the list first.`);
      return false;
    }
    setError("");
    setDirty(false);
    dirtyRef.current = false;
    setExternalPending(false);
    onApply(parsed);
    return true;
  };

  const reloadFromForm = () => {
    setText(JSON.stringify(settings, null, 2));
    setDirty(false);
    dirtyRef.current = false;
    setExternalPending(false);
    setError("");
  };

  return (
    <section className="card json-editor-card">
      <div className="json-head">
        <h3 id="advanced-json-title">Advanced JSON (full settings)</h3>
        <div className="json-buttons" onMouseDown={(event) => event.preventDefault()}>
          <button
            type="button"
            className="btn btn-xs btn-quiet"
            data-testid="reload-json"
            title="Discard editor text and show current form settings"
            onClick={reloadFromForm}
          >
            Reload
          </button>
          <button
            type="button"
            className="btn btn-xs btn-quiet"
            onClick={() => {
              try {
                setText(JSON.stringify(JSON.parse(textRef.current), null, 2));
                setError("");
              } catch (err) {
                setError(`Invalid JSON: ${(err as Error).message}`);
              }
            }}
          >
            Format
          </button>
          <button
            type="button"
            className="btn btn-xs"
            data-testid="apply-json"
            onClick={() => applyNow(textRef.current)}
          >
            Apply JSON
          </button>
        </div>
      </div>

      {unknownKeys.length > 0 ? (
        <p className="json-unknown muted" data-testid="json-unknown-count">
          {unknownKeys.length} key(s) outside this schema are preserved: {unknownKeys.slice(0, 4).join(", ")}
          {unknownKeys.length > 4 ? "…" : ""}
        </p>
      ) : null}

      {externalPending && dirty ? (
        <div className="json-external-banner" onMouseDown={(event) => event.preventDefault()}>
          <span>Form settings changed while you are editing.</span>
          <button type="button" className="btn btn-xs btn-quiet" onClick={reloadFromForm}>Reload from form</button>
        </div>
      ) : null}

      <textarea
        aria-labelledby="advanced-json-title"
        className="json-textarea"
        rows={12}
        spellCheck={false}
        value={text}
        data-testid="generate-settings-json"
        onFocus={() => { focusedRef.current = true; }}
        onChange={(event) => {
          setText(event.target.value);
          setDirty(true);
          dirtyRef.current = true;
        }}
        onBlur={() => {
          focusedRef.current = false;
          if (dirtyRef.current) applyNow(textRef.current);
        }}
        onKeyDown={(event) => {
          if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
            event.preventDefault();
            applyNow(textRef.current);
          }
        }}
      />
      <div className="json-footer">
        <small className="muted">Unknown keys and studio_pose_camera pass through untouched · Ctrl+Enter to apply</small>
        {dirty ? <span className="json-dirty-hint">Unsaved text in editor</span> : null}
      </div>
      {error ? <p className="pf-error json-error" role="alert" data-testid="json-error">{error}</p> : null}
    </section>
  );
}
