"""Graph and block persistence stores inside <workspaces>/studio/.

Atomic writes (.tmp + os.replace) and strict path containment (slug whitelist +
resolve().parent check).
"""
from __future__ import annotations

import copy
import json
import os
import re
import time
import uuid
from pathlib import Path
from typing import Any

from .ir import normalize_graph

_SAFE_SLUG_RE = re.compile(r"^[a-zA-Z0-9_-]{1,80}$")


def slugify(value: Any) -> str:
    text = re.sub(r"[^a-zA-Z0-9_-]+", "-", str(value or "").strip()).strip("-").lower()
    text = text[:80].strip("-")
    return text or "workflow"


def unique_slug(base: str, exists: Any) -> str:
    candidate = slugify(base)
    if not exists(candidate):
        return candidate
    for i in range(2, 10000):
        suffix = f"-{i}"
        cand = f"{candidate[:80 - len(suffix)]}{suffix}"
        if not exists(cand):
            return cand
    return f"{candidate[:72]}-{uuid.uuid4().hex[:6]}"


class _JsonDirStore:
    def __init__(self, root: Path | str) -> None:
        self.root = Path(root)

    def _ensure_root(self) -> Path:
        self.root.mkdir(parents=True, exist_ok=True)
        return self.root.resolve()

    def _path_for_slug(self, slug: Any) -> Path:
        text = str(slug or "").strip()
        if not _SAFE_SLUG_RE.match(text):
            raise ValueError(f"Invalid slug '{slug}': only letters, digits, '_' and '-' are allowed.")
        resolved_root = self._ensure_root()
        path = (resolved_root / f"{text}.json").resolve()
        if path.parent != resolved_root:
            raise ValueError(f"Unsafe path outside store root for slug '{slug}'.")
        return path

    def _write_atomic(self, path: Path, payload: dict[str, Any]) -> None:
        self._ensure_root()
        tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex[:8]}.tmp")
        try:
            tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, path)
        finally:
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass


class GraphStore(_JsonDirStore):
    def exists(self, slug: str) -> bool:
        return self._path_for_slug(slug).is_file()

    def list(self) -> list[dict[str, Any]]:
        self._ensure_root()
        out: list[dict[str, Any]] = []
        for path in sorted(self.root.glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if not isinstance(data, dict):
                continue
            graph = data.get("graph") if isinstance(data.get("graph"), dict) else data
            nodes = graph.get("nodes") if isinstance(graph.get("nodes"), list) else []
            out.append({
                "slug": path.stem,
                "id": str(graph.get("id") or data.get("id") or path.stem),
                "name": str(data.get("name") or graph.get("name") or path.stem),
                "updated_at": float(data.get("updated_at") or path.stat().st_mtime),
                "node_count": len(nodes),
            })
        out.sort(key=lambda item: item["updated_at"], reverse=True)
        return out

    def load(self, slug: str) -> dict[str, Any] | None:
        path = self._path_for_slug(slug)
        if not path.is_file():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ValueError(f"Stored graph '{slug}' is unreadable: {exc}") from exc
        graph = data.get("graph") if isinstance(data.get("graph"), dict) else data
        return {
            "slug": path.stem,
            "id": str(graph.get("id") or path.stem),
            "name": str(data.get("name") or graph.get("name") or path.stem),
            "updated_at": float(data.get("updated_at") or path.stat().st_mtime),
            "graph": graph,
        }

    def save(self, graph: dict[str, Any], name: str | None = None, *, slug: str | None = None, overwrite: bool = False) -> dict[str, Any]:
        norm = normalize_graph(graph)
        if name:
            norm["name"] = str(name)
        if slug is not None:
            clean_slug = slugify(slug)
            path = self._path_for_slug(clean_slug)
        else:
            clean_slug = unique_slug(norm.get("name") or "workflow", self.exists)
            path = self._path_for_slug(clean_slug)
        now = time.time()
        record = {
            "slug": clean_slug,
            "id": norm["id"],
            "name": norm["name"],
            "updated_at": now,
            "graph": norm,
        }
        self._write_atomic(path, record)
        return record

    def delete(self, slug: str) -> bool:
        path = self._path_for_slug(slug)
        if not path.is_file():
            return False
        os.remove(path)
        return True


class BlockStore(_JsonDirStore):
    def save(
        self,
        graph: dict[str, Any],
        name: str | None = None,
        *,
        interface: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        norm = normalize_graph(graph)
        base_slug = slugify(name or norm.get("name") or "block")
        slug = unique_slug(base_slug, lambda s: self._path_for_slug(s).is_file())
        block_id = slug
        now = time.time()
        block = {
            "id": block_id,
            "name": str(name or norm.get("name") or block_id),
            "created_at": now,
            "updated_at": now,
            "graph": norm,
        }
        if isinstance(interface, dict):
            # Macro recipe: inner graph + typed interface, inserted as one ``subgraph`` node.
            block["kind"] = "macro"
            block["interface"] = copy.deepcopy(interface)
        self._write_atomic(self._path_for_slug(slug), block)
        return block

    def load(self, block_id: str) -> dict[str, Any] | None:
        path = self._path_for_slug(block_id)
        if not path.is_file():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ValueError(f"Stored block '{block_id}' is unreadable: {exc}") from exc
        return data if isinstance(data, dict) else None

    def list(self) -> list[dict[str, Any]]:
        self._ensure_root()
        out: list[dict[str, Any]] = []
        for path in sorted(self.root.glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(data, dict) and isinstance(data.get("graph"), dict):
                out.append(data)
        out.sort(key=lambda item: item.get("updated_at", 0), reverse=True)
        return out

    def rename(self, block_id: str, name: str) -> dict[str, Any] | None:
        clean = str(name or "").strip()
        if not clean:
            raise ValueError("Block name is required.")
        path = self._path_for_slug(block_id)
        if not path.is_file():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ValueError(f"Stored block '{block_id}' is unreadable: {exc}") from exc
        if not isinstance(data, dict):
            raise ValueError(f"Stored block '{block_id}' is unreadable.")
        data["name"] = clean
        if isinstance(data.get("graph"), dict):
            data["graph"]["name"] = clean
        data["updated_at"] = time.time()
        self._write_atomic(path, data)
        return data

    def delete(self, block_id: str) -> bool:
        path = self._path_for_slug(block_id)
        if not path.is_file():
            return False
        os.remove(path)
        return True
