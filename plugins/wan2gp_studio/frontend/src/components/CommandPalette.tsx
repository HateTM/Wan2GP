import { useEffect, useMemo, useState, type KeyboardEvent } from "react";
import { ModalDialog } from "./ModalDialog";
import { ROUTES, ROUTE_GROUPS } from "../app/routes";

export interface CommandPaletteProps {
  currentKey: string;
  dockDismissed: boolean;
  onToggleDock: () => void;
  onOpenHelp: () => void;
  onClose: () => void;
}

interface CommandItem {
  id: string;
  label: string;
  detail: string;
  group: string;
  keywords: string;
  run: () => void;
}

export function CommandPalette({
  currentKey,
  dockDismissed,
  onToggleDock,
  onOpenHelp,
  onClose,
}: CommandPaletteProps) {
  const [query, setQuery] = useState("");
  const [activeIndex, setActiveIndex] = useState(0);

  const groupLabel = (groupId: string) => ROUTE_GROUPS.find((group) => group.id === groupId)?.label || groupId;

  const items = useMemo<CommandItem[]>(() => {
    const routeItems = ROUTES.map((route) => {
      const group = groupLabel(route.group);
      return {
        id: `route-${route.key}`,
        label: route.key === currentKey ? `${route.label} · current` : route.label,
        detail: route.developer ? "Developer tools · beta" : `${group} screen`,
        group,
        keywords: `${route.key} ${route.label} ${group}${route.developer ? " developer beta" : ""}`,
        run: () => { window.location.hash = route.hash; },
      };
    });
    return [
      ...routeItems,
      {
        id: "action-help",
        label: "Help & shortcuts",
        detail: "Shortcuts, drafts and glossary",
        group: "Actions",
        keywords: "help shortcuts keyboard guide glossary docs",
        run: onOpenHelp,
      },
      {
        id: "action-dock",
        label: dockDismissed ? "Show media dock" : "Hide media dock",
        detail: "Recent outputs bar along the bottom",
        group: "Actions",
        keywords: "media dock recent outputs bar bottom show hide",
        run: onToggleDock,
      },
    ];
    // onOpenHelp and onToggleDock are stable enough for the palette lifetime.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentKey, dockDismissed]);

  const results = useMemo(() => {
    const tokens = query.trim().toLowerCase().split(/\s+/).filter(Boolean);
    if (!tokens.length) return items;
    return items.filter((item) => {
      const haystack = `${item.label} ${item.detail} ${item.keywords}`.toLowerCase();
      return tokens.every((token) => haystack.includes(token));
    });
  }, [items, query]);

  const active = results[activeIndex] || null;
  const optionId = (id: string) => `command-option-${id}`;
  const listboxId = "command-listbox";

  useEffect(() => {
    if (activeIndex >= results.length) setActiveIndex(Math.max(0, results.length - 1));
  }, [activeIndex, results.length]);

  useEffect(() => {
    if (!active) return;
    document.getElementById(optionId(active.id))?.scrollIntoView({ block: "nearest" });
  });

  const activate = (item: CommandItem | null) => {
    if (!item) return;
    item.run();
    onClose();
  };

  const onInputKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      if (results.length) setActiveIndex((index) => (index + 1) % results.length);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      if (results.length) setActiveIndex((index) => (index - 1 + results.length) % results.length);
    } else if (event.key === "Home") {
      event.preventDefault();
      setActiveIndex(0);
    } else if (event.key === "End") {
      event.preventDefault();
      setActiveIndex(Math.max(0, results.length - 1));
    } else if (event.key === "Enter") {
      event.preventDefault();
      activate(active);
    }
  };

  return (
    <ModalDialog
      className="lightbox-backdrop command-backdrop"
      ariaLabel="Command palette"
      testId="command-palette"
      onClose={onClose}
    >
      <div className="card command-palette">
        <div className="command-search-row">
          <span aria-hidden="true" className="command-search-icon">⌕</span>
          <input
            type="search"
            className="command-input"
            value={query}
            onChange={(event) => {
              setQuery(event.target.value);
              setActiveIndex(0);
            }}
            onKeyDown={onInputKeyDown}
            placeholder="Search screens and actions…"
            aria-label="Search screens and actions"
            role="combobox"
            aria-expanded="true"
            aria-controls={listboxId}
            aria-activedescendant={active ? optionId(active.id) : undefined}
            autoComplete="off"
            spellCheck={false}
            data-autofocus
            data-testid="command-palette-input"
          />
          <kbd>Esc</kbd>
        </div>
        <div id={listboxId} role="listbox" aria-label="Commands" className="command-list">
          {results.map((item, index) => {
            const previous = results[index - 1];
            const showGroup = !previous || previous.group !== item.group;
            const selected = index === activeIndex;
            return (
              <div key={item.id} className="command-entry" role="presentation">
                {showGroup ? <div className="command-group-label" aria-hidden="true">{item.group}</div> : null}
                <button
                  type="button"
                  id={optionId(item.id)}
                  role="option"
                  aria-selected={selected}
                  tabIndex={-1}
                  className={`command-option${selected ? " is-active" : ""}`}
                  onMouseEnter={() => setActiveIndex(index)}
                  onClick={() => activate(item)}
                >
                  <span>{item.label}</span>
                  <small>{item.detail}</small>
                </button>
              </div>
            );
          })}
          {!results.length ? <p className="muted command-empty">No matching screens or actions.</p> : null}
        </div>
        <footer className="command-footer muted">
          <span>↑↓ navigate · Enter open</span>
          <span>Esc close</span>
        </footer>
      </div>
    </ModalDialog>
  );
}
