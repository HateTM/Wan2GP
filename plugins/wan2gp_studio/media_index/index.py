# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Lazy, incremental, thread-safe filesystem index over WanGP media output roots."""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from typing import Any, Callable, Iterable

from .probe import (
    SKIPPED_DIRECTORIES,
    _audio_facts,
    _image_facts,
    _video_facts,
    _world_facts,
    media_id_for,
    media_kind,
    parse_filename,
)

logger = logging.getLogger("wangp.studio")


class MediaIndex:
    """Lazy, thread-safe index over the configured media roots."""

    def __init__(
        self,
        roots_provider: Callable[[], Iterable[str]],
        extra_roots: Iterable[str] = (),
        min_refresh_interval: float = 3.0,
        full_scan_interval: float = 60.0,
    ) -> None:
        self._roots_provider = roots_provider
        self._extra_roots = tuple(extra_roots)
        self._min_refresh_interval = float(min_refresh_interval)
        self._full_scan_interval = max(0.0, float(full_scan_interval))
        self._lock = threading.RLock()
        self._scan_lock = threading.Lock()
        self._first_scan = threading.Event()
        self._entries: dict[str, dict[str, Any]] = {}
        self._generation = 0
        self._fact_cache: dict[str, tuple[tuple[int, int], dict[str, Any]]] = {}
        self._dir_cache: dict[str, dict[str, Any]] = {}
        self._scan_stats: dict[str, Any] = {
            "mode": "none",
            "directories": 0,
            "visited_directories": 0,
            "reused_directories": 0,
            "files": 0,
            "duration_ms": 0.0,
        }
        self._scanned_at = 0.0
        self._last_full_scan = 0.0

    # -- roots ---------------------------------------------------------
    def roots(self) -> list[str]:
        values: list[str] = []
        try:
            values.extend(self._roots_provider() or [])
        except Exception:
            pass
        values.extend(self._extra_roots)
        roots: list[str] = []
        for value in values:
            if not isinstance(value, str) or not value.strip():
                continue
            path = os.path.abspath(os.path.expanduser(value.strip()))
            if os.path.isdir(path) and path not in roots:
                roots.append(path)
        return roots

    # -- scanning ------------------------------------------------------
    def refresh(self, force: bool = False, wait: bool | None = None) -> dict[str, Any]:
        """Schedule a rescan. First scan and ``wait=True`` block; later rescans run in background."""
        with self._lock:
            now = time.time()
            need_first = not self._first_scan.is_set()
            stale = force or need_first or now - self._scanned_at >= self._min_refresh_interval
            full = force or need_first or (now - self._last_full_scan) >= self._full_scan_interval
        if not stale:
            return self.stats()
        if wait is None:
            wait = need_first or force
        if wait:
            with self._scan_lock:
                self._do_scan(full=full)
            return self.stats()
        if not self._scan_lock.acquire(blocking=False):
            return self.stats()
        threading.Thread(
            target=self._scan_then_release,
            args=(full,),
            name="studio-media-scan",
            daemon=True,
        ).start()
        return self.stats()

    def _scan_then_release(self, full: bool = False) -> None:
        try:
            self._do_scan(full=full)
        finally:
            self._scan_lock.release()

    @staticmethod
    def _entry_for(
        path: str,
        name: str,
        kind: str,
        relative: str,
        root: str,
        stat: os.stat_result,
    ) -> dict[str, Any]:
        entry_id = media_id_for(path)
        return {
            "id": entry_id,
            "path": path,
            "name": name,
            "relative": relative,
            "root": root,
            "kind": kind,
            "size": int(stat.st_size),
            "mtime": float(stat.st_mtime),
            "mtime_ns": int(stat.st_mtime_ns),
        }

    def _scan_directory(
        self,
        dirpath: str,
        root: str,
        entries: dict[str, dict[str, Any]],
        counters: dict[str, int],
        seen_dirs: set[str],
    ) -> list[str]:
        try:
            dir_stat = os.stat(dirpath)
        except OSError:
            return []
        key = os.path.normcase(dirpath)
        seen_dirs.add(key)
        cached = self._dir_cache.get(key)
        if cached is not None and cached["mtime_ns"] == int(dir_stat.st_mtime_ns):
            counters["reused"] += 1
            for entry in cached["entries"]:
                entries[entry["id"]] = entry
            return list(cached["subdirs"])
        counters["visited"] += 1
        try:
            with os.scandir(dirpath) as iterator:
                items = list(iterator)
        except OSError:
            return []
        subdirs: list[str] = []
        dir_entries: list[dict[str, Any]] = []
        for item in items:
            if item.name.startswith("."):
                continue
            try:
                if item.is_dir(follow_symlinks=False):
                    if item.name in SKIPPED_DIRECTORIES:
                        continue
                    subdirs.append(item.path)
                    continue
                if not item.is_file(follow_symlinks=False):
                    continue
                file_stat = item.stat(follow_symlinks=False)
            except OSError:
                continue
            kind = media_kind(item.name)
            if kind is None:
                continue
            entry = self._entry_for(
                item.path,
                item.name,
                kind,
                os.path.relpath(item.path, root).replace(os.sep, "/"),
                root,
                file_stat,
            )
            dir_entries.append(entry)
            entries[entry["id"]] = entry
        subdirs.sort(key=str.casefold)
        dir_entries.sort(key=lambda entry: entry["name"].casefold())
        counters["files"] += len(dir_entries)
        self._dir_cache[key] = {
            "mtime_ns": int(dir_stat.st_mtime_ns),
            "entries": dir_entries,
            "subdirs": subdirs,
        }
        return subdirs

    def _do_scan(self, full: bool = False) -> None:
        if full:
            self._dir_cache.clear()
        entries: dict[str, dict[str, Any]] = {}
        counters = {"visited": 0, "reused": 0, "files": 0}
        seen_dirs: set[str] = set()
        with self._lock:
            scan_generation = self._generation
        started_at = time.perf_counter()
        for root in self.roots():
            stack = [root]
            while stack:
                dirpath = stack.pop()
                key = os.path.normcase(dirpath)
                if key in seen_dirs:
                    continue
                stack.extend(self._scan_directory(dirpath, root, entries, counters, seen_dirs))
        duration_ms = round((time.perf_counter() - started_at) * 1000.0, 2)
        with self._lock:
            for media_id, entry in self._entries.items():
                if media_id not in entries and entry.get("generation", 0) > scan_generation:
                    entries[media_id] = entry
            self._entries = entries
            self._scanned_at = time.time()
            if full:
                self._last_full_scan = self._scanned_at
            self._scan_stats = {
                "mode": "full" if full else "incremental",
                "directories": len(seen_dirs),
                "visited_directories": counters["visited"],
                "reused_directories": counters["reused"],
                "files": len(entries),
                "duration_ms": duration_ms,
            }
            for stale in [key for key in self._fact_cache if key not in entries]:
                self._fact_cache.pop(stale, None)
            for stale in [key for key in self._dir_cache if key not in seen_dirs]:
                self._dir_cache.pop(stale, None)
        self._first_scan.set()

    def index_file(self, path: str) -> dict[str, Any] | None:
        """Index one file without walking every media root."""
        path = os.path.abspath(os.path.expanduser(path))
        root = self._matching_root(path)
        if root is None:
            return None
        kind = media_kind(os.path.basename(path))
        if kind is None:
            return None
        try:
            stat = os.stat(path)
        except OSError:
            return None
        entry_id = media_id_for(path)
        entry = {
            "id": entry_id,
            "path": path,
            "name": os.path.basename(path),
            "relative": os.path.relpath(path, root).replace(os.sep, "/"),
            "root": root,
            "kind": kind,
            "size": int(stat.st_size),
            "mtime": float(stat.st_mtime),
            "mtime_ns": int(stat.st_mtime_ns),
        }
        parent = os.path.dirname(path)
        with self._lock:
            self._generation += 1
            entry["generation"] = self._generation
            self._entries[entry_id] = entry
            self._fact_cache.pop(entry_id, None)
            cached = self._dir_cache.get(os.path.normcase(parent))
            if cached is not None:
                cached["entries"] = [item for item in cached["entries"] if item["id"] != entry_id]
                cached["entries"].append(entry)
                try:
                    cached["mtime_ns"] = int(os.stat(parent).st_mtime_ns)
                except OSError:
                    cached["mtime_ns"] = -1
        return entry

    def stats(self) -> dict[str, Any]:
        kinds: dict[str, int] = {}
        for entry in self._entries.values():
            kinds[entry["kind"]] = kinds.get(entry["kind"], 0) + 1
        return {
            "total": len(self._entries),
            "kinds": kinds,
            "roots": self.roots(),
            "scanned_at": self._scanned_at,
            "scan": dict(self._scan_stats),
        }

    # -- lookup & facts ------------------------------------------------
    def get(self, media_id: str) -> dict[str, Any] | None:
        with self._lock:
            return self._entries.get(media_id)

    def facts(self, entry: dict[str, Any]) -> dict[str, Any]:
        stamp = (entry["mtime_ns"], entry["size"])
        with self._lock:
            cached = self._fact_cache.get(entry["id"])
            if cached and cached[0] == stamp:
                return dict(cached[1])
        facts: dict[str, Any] = {}
        kind = entry["kind"]
        try:
            if kind == "image":
                facts = _image_facts(entry["path"])
            elif kind == "video":
                facts = _video_facts(entry["path"])
            elif kind == "audio":
                facts = _audio_facts(entry["path"])
            elif kind == "world":
                facts = _world_facts(entry["path"])
        except Exception as exc:
            logger.warning("Media facts failed for %s: %s", entry["path"], exc)
            facts = {}
        with self._lock:
            self._fact_cache[entry["id"]] = (stamp, dict(facts))
        return facts

    # -- read models ---------------------------------------------------
    def card(self, entry: dict[str, Any], *, include_path: bool = False) -> dict[str, Any]:
        keys = ("id", "kind", "name", "relative", "size", "mtime")
        if include_path:
            keys += ("root", "path")
        payload = {key: entry[key] for key in keys}
        payload.update(parse_filename(entry["name"]))
        payload.update(self.facts(entry))
        return payload

    def query(
        self,
        kind: str | None = None,
        q: str = "",
        sort: str = "date_desc",
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        kind = (kind or "").strip().lower() or None
        if kind in ("all", "any", "*"):
            kind = None
        needle = (q or "").strip().casefold()
        with self._lock:
            items = [entry for entry in self._entries.values() if kind is None or entry["kind"] == kind]
        if needle:
            items = [
                entry for entry in items
                if needle in entry["name"].casefold()
                or needle in parse_filename(entry["name"])["prompt_hint"].casefold()
            ]
        if sort == "date_asc":
            items.sort(key=lambda entry: (entry["mtime"], entry["name"]))
        elif sort == "name_asc":
            items.sort(key=lambda entry: entry["name"].casefold())
        elif sort == "name_desc":
            items.sort(key=lambda entry: entry["name"].casefold(), reverse=True)
        elif sort == "size_desc":
            items.sort(key=lambda entry: (entry["size"], entry["name"]), reverse=True)
        elif sort == "size_asc":
            items.sort(key=lambda entry: (entry["size"], entry["name"]))
        else:
            items.sort(key=lambda entry: (entry["mtime"], entry["name"]), reverse=True)
        total = len(items)
        limit = max(1, min(int(limit), 200))
        offset = max(0, int(offset))
        return {
            "total": total,
            "offset": offset,
            "limit": limit,
            "items": [self.card(entry) for entry in items[offset:offset + limit]],
        }

    def detail(self, entry: dict[str, Any]) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "item": self.card(entry, include_path=True),
            "metadata": None,
            "world": None,
            "links": [],
        }
        kind = entry["kind"]
        path = entry["path"]
        try:
            if kind == "image":
                from shared.utils.audio_video import read_image_metadata

                payload["metadata"] = read_image_metadata(path)
            elif kind == "video":
                from shared.utils.video_metadata import read_metadata_from_video

                payload["metadata"] = read_metadata_from_video(path)
            elif kind == "audio":
                from shared.utils.audio_metadata import read_audio_metadata

                payload["metadata"] = read_audio_metadata(path)
            elif kind == "world":
                from shared.utils.world_outputs import read_world_metadata, video_path, world_summary

                payload["metadata"] = read_world_metadata(path)
                payload["world"] = world_summary(path, segments=True)
                sibling = video_path(path)
                if os.path.isfile(sibling):
                    payload["links"].append({
                        "kind": "video",
                        "path": sibling,
                        "id": media_id_for(sibling),
                        "name": os.path.basename(sibling),
                    })
            elif kind == "3d":
                from shared.utils.mesh_outputs import read_mesh_metadata

                payload["metadata"] = read_mesh_metadata(path)
            elif kind == "app":
                from shared.utils.app_outputs import read_app_metadata

                payload["metadata"] = read_app_metadata(path)
        except Exception as exc:
            payload["metadata_error"] = f"{type(exc).__name__}: {exc}"
        sidecar = os.path.splitext(entry["path"])[0] + ".json"
        if os.path.isfile(sidecar):
            try:
                with open(sidecar, encoding="utf-8") as handle:
                    data = json.load(handle)
                workflow = data.get("workflow") if isinstance(data, dict) else None
                if isinstance(workflow, dict) and workflow:
                    payload["workflow"] = {
                        key: value for key, value in workflow.items()
                        if isinstance(value, (str, int, float, list, dict))
                    }
            except (OSError, ValueError):
                pass
        return payload

    # -- actions -------------------------------------------------------
    def _matching_root(self, path: str) -> str | None:
        normalized = os.path.normcase(os.path.realpath(os.path.abspath(os.path.expanduser(path))))
        for root in self.roots():
            base = os.path.normcase(os.path.realpath(os.path.abspath(os.path.expanduser(root))))
            if normalized == base or normalized.startswith(base + os.sep):
                return root
        return None

    def _inside_roots(self, path: str) -> bool:
        return self._matching_root(path) is not None

    def delete(self, media_id: str, *, remove_sidecar: bool = True) -> bool:
        entry = self.get(media_id)
        if entry is None:
            return False
        path = entry["path"]
        if not self._inside_roots(path):
            raise ValueError("Refusing to delete a file outside the media roots.")
        os.remove(path)
        if remove_sidecar:
            sidecar = os.path.splitext(path)[0] + ".json"
            if os.path.isfile(sidecar):
                try:
                    os.remove(sidecar)
                except OSError:
                    pass
        with self._lock:
            self._entries.pop(media_id, None)
            self._fact_cache.pop(media_id, None)
            cached = self._dir_cache.get(os.path.normcase(os.path.dirname(path)))
            if cached is not None:
                cached["entries"] = [item for item in cached["entries"] if item["id"] != media_id]
        self.refresh(force=True, wait=False)
        return True
