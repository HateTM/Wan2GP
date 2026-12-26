import { useState, type ReactNode } from "react";

export function FirstRunHint({
  id,
  title,
  children,
}: {
  id: string;
  title: string;
  children: ReactNode;
}) {
  const storageKey = `studio.onboarding.${id}.v1`;
  const [dismissed, setDismissed] = useState(() => {
    try {
      return localStorage.getItem(storageKey) === "dismissed";
    } catch {
      return false;
    }
  });

  if (dismissed) return null;

  const dismiss = () => {
    setDismissed(true);
    try {
      localStorage.setItem(storageKey, "dismissed");
    } catch {
      // ignore unavailable storage
    }
  };

  return (
    <aside className="first-run-hint" role="note" data-testid={`first-run-${id}`}>
      <div>
        <strong>{title}</strong>
        <p className="muted">{children}</p>
      </div>
      <button
        type="button"
        className="btn btn-sm btn-quiet"
        onClick={dismiss}
        aria-label={`Dismiss ${title} hint`}
        data-testid={`first-run-dismiss-${id}`}
      >
        Got it
      </button>
    </aside>
  );
}
