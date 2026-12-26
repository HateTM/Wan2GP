import type {
  GraphBlockEntry,
  GraphCatalogResponse,
  GraphNodeTypeInfo,
  GraphTemplateEntry,
  GraphWorkflowSummary,
} from "../../api/graphs";

export interface WorkflowSidebarProps {
  search: string;
  onSearchChange: (value: string) => void;
  availableTypes: GraphNodeTypeInfo[];
  catalogLoading: boolean;
  catalogError: unknown;
  blocks: GraphBlockEntry[];
  templates: GraphTemplateEntry[];
  workflows: GraphWorkflowSummary[];
  onAddNode: (info: GraphNodeTypeInfo) => void;
  onSaveBlock: () => void;
  onInsertBlock: (block: GraphBlockEntry) => void;
  onDeleteBlock: (blockId: string) => void;
  onLoadTemplate: (template: GraphTemplateEntry) => void;
  onOpenTemplates: () => void;
  onOpenWorkflow: (slug: string) => void;
  onDeleteWorkflow: (slug: string) => void;
}

export function WorkflowSidebar({
  search,
  onSearchChange,
  availableTypes,
  catalogLoading,
  catalogError,
  blocks,
  templates,
  workflows,
  onAddNode,
  onSaveBlock,
  onInsertBlock,
  onDeleteBlock,
  onLoadTemplate,
  onOpenTemplates,
  onOpenWorkflow,
  onDeleteWorkflow,
}: WorkflowSidebarProps) {
  return (
    <aside className="wf-panel" aria-label="Node palette and library">
      <label className="wf-section-title" htmlFor="workflow-search">Add node</label>
      <input
        id="workflow-search"
        className="input"
        type="search"
        placeholder="Search node types…"
        value={search}
        onChange={(e) => onSearchChange(e.target.value)}
        data-testid="workflow-node-search"
      />
      <div className="wf-type-list">
        {availableTypes.map((info) => (
          <button
            key={info.type}
            type="button"
            className="wf-type-btn"
            data-node-type={info.type}
            onClick={() => onAddNode(info)}
          >
            <span>{info.title}</span>
            <small>{info.type}</small>
          </button>
        ))}
        {catalogLoading ? <p className="muted">Loading catalog…</p> : null}
        {catalogError ? <p className="error-text">Catalog failed: {String(catalogError)}</p> : null}
      </div>

      <div className="wf-section-title">Reusable blocks</div>
      <button type="button" className="btn btn-secondary btn-sm" onClick={onSaveBlock}>
        Save selection as block
      </button>
      <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
        {blocks.map((block) => (
          <div className="wf-library-item" key={block.id}>
            <button
              type="button"
              className="btn btn-quiet btn-sm"
              data-testid={`block-insert-${block.id}`}
              data-macro={block.kind === "macro" ? "true" : undefined}
              onClick={() => onInsertBlock(block)}
            >
              {block.kind === "macro" ? "◆ " : "+ "}{block.name}{block.kind === "macro" ? " (macro)" : ""}
            </button>
            <button
              type="button"
              className="btn btn-quiet btn-sm"
              title="Delete block"
              onClick={() => onDeleteBlock(block.id)}
            >
              ×
            </button>
          </div>
        ))}
      </div>

      <div className="wf-section-title">Templates</div>
      <button type="button" className="btn btn-secondary btn-sm" data-testid="workflow-sidebar-templates" onClick={onOpenTemplates}>
        Browse all templates…
      </button>
      <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
        {templates.map((template) => (
          <button
            key={template.id}
            type="button"
            className="btn btn-quiet btn-sm wf-template-btn"
            style={{ textAlign: "left" }}
            title={template.ready === false ? (template.missing ?? []).join("; ") : template.description}
            data-template-id={template.id}
            onClick={() => onLoadTemplate(template)}
          >
            {template.name}
          </button>
        ))}
      </div>

      <div className="wf-section-title">Saved workflows</div>
      <div style={{ display: "flex", flexDirection: "column", gap: 5 }}>
        {workflows.map((item) => (
          <div className="wf-library-item" key={item.slug} data-workflow-slug={item.slug}>
            <button type="button" className="btn btn-quiet btn-sm" onClick={() => onOpenWorkflow(item.slug)}>
              {item.name}
            </button>
            <button type="button" className="btn btn-quiet btn-sm" onClick={() => onDeleteWorkflow(item.slug)}>
              ×
            </button>
          </div>
        ))}
        {!workflows.length ? <span className="muted" style={{ fontSize: 11 }}>No saved workflows yet</span> : null}
      </div>
    </aside>
  );
}

export type { GraphCatalogResponse };
