import { useEffect } from "react";

export interface WorkflowNodeMenuState {
  nodeId: string;
  x: number;
  y: number;
}

/** Right-click menu of a node: the run actions that start at this node. Closes on an outside click or Escape. */
export function WorkflowNodeMenu({
  menu,
  nodeName,
  runActive,
  onClose,
  onRunUpTo,
}: {
  menu: WorkflowNodeMenuState | null;
  nodeName: string;
  runActive: boolean;
  onClose: () => void;
  onRunUpTo: (nodeId: string) => void;
}) {
  useEffect(() => {
    if (!menu) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("pointerdown", onClose);
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("pointerdown", onClose);
      window.removeEventListener("keydown", onKey);
    };
  }, [menu, onClose]);
  if (!menu) return null;
  return (
    <div
      className="wf-node-menu"
      style={{ left: menu.x, top: menu.y }}
      data-testid="workflow-node-menu"
      data-node-id={menu.nodeId}
      onPointerDown={(event) => event.stopPropagation()}
      onContextMenu={(event) => event.preventDefault()}
    >
      <div className="wf-node-menu-title">{nodeName}</div>
      <button
        type="button"
        className="btn btn-secondary btn-sm"
        data-testid="node-menu-run-up-to"
        disabled={runActive}
        title="Run this node and everything it depends on; the nodes after it are left as they are"
        onClick={() => {
          onRunUpTo(menu.nodeId);
          onClose();
        }}
      >
        Run up to this node
      </button>
    </div>
  );
}
