"""Local Pose Library. Only generated identifiers ever become filenames."""
import hashlib
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import shutil
import stat
import threading
import time
import zipfile

from PIL import Image

LOCK = threading.RLock()
FILE = 16 << 20
TOTAL = 64 << 20
TTL = 1800
GENERIC_ENTRIES = 128
PACK_ENTRIES = 512
PACK_TOTAL = 128 << 20
PACK_MARKER = "resources/poses/poses.json"
PACK_VERSIONS = {1, 2}
META_LIST = {
    "aliases": (32, 64),
    "acts": (32, 64),
    "stages": (16, 32),
    "variants": (32, 256),
    "pitfalls": (32, 256),
    "danbooru": (64, 64),
    "people": (16, 64),
}
META_TEXT = {"category": 64, "camera": 256, "promptHint": 1000}
META_FIELDS = tuple(META_LIST) + tuple(META_TEXT)


def require(ok, message="Invalid pose data"):
    if not ok:
        raise ValueError(message)


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix("." + secrets.token_hex(12))
    try:
        with temp.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def _safe_name(name):
    require(not name.startswith("/") and not re.search(r"[:\\\x00]", name)
            and ".." not in name.split("/") and name.count("/") <= 8)
    return name


def unpack(name, raw, *, max_entries=GENERIC_ENTRIES, max_total=TOTAL, max_file=FILE):
    require(raw and len(raw) <= max_total, "Upload size limit")
    if not name.lower().endswith(".zip"):
        yield name, raw
        return
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        require(0 < len(archive.filelist) <= max_entries, "Archive entry limit")
        total = 0
        seen = set()
        for info in archive.infolist():
            name = info.orig_filename
            require(not stat.S_ISLNK(info.external_attr >> 16) and not info.flag_bits & 1)
            _safe_name(name)
            require(name.casefold() not in seen, "Duplicate filename")
            seen.add(name.casefold())
            if info.is_dir():
                continue
            total += info.file_size
            require(total <= max_total and info.file_size <= max_file and
                    info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
                    "Archive size limit")
            with archive.open(info) as stream:
                data = stream.read(max_file + 1)
            require(len(data) == info.file_size)
            yield name, data


def parse_json(raw, *, max_bytes=1 << 20, max_items=512):
    require(len(raw) <= max_bytes)
    value = json.loads(raw.decode("utf-8-sig"))
    def check(obj, depth):
        require(depth <= 12, "JSON nesting limit")
        if isinstance(obj, (dict, list)):
            require(len(obj) <= max_items)
            for child in obj.values() if isinstance(obj, dict) else obj:
                check(child, depth + 1)
        elif isinstance(obj, float):
            require(math.isfinite(obj))
    check(value, 0)
    if isinstance(value, list) and len(value) == 1:
        value = value[0]
    require(isinstance(value, dict))
    return value


def parse_pose(obj):
    if "joints" not in obj:
        from .adapters import foreign
        return foreign(obj)
    require(obj.get("version") == 1 and isinstance(obj.get("joints"), dict), "Unsupported rig version")
    joints = obj["joints"]
    require(0 < len(joints) <= 128)
    for name, vec in joints.items():
        require(re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,63}", name) and isinstance(vec, dict))
        require(set(vec) == set("xyz") and all(type(v) in (float, int) and abs(v) <= 360 for v in vec.values()))
    return {"kind": "rig", "joints": joints}


def inspect_entry(name, data):
    require(0 < len(data) <= FILE and len(name) <= 256)
    path = PurePosixPath(name)
    ext = path.suffix.lower()
    if ext == ".json":
        return parse_pose(parse_json(data)), "application/json"
    fmt = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".webp": "WEBP"}.get(ext)
    require(fmt, "Unsupported file type")
    with Image.open(io.BytesIO(data), formats=[fmt]) as im:
        require(im.format == fmt and im.width * im.height <= 16777216 and not getattr(im, "is_animated", False))
        im.load()
    return {"kind": "control-map"}, Image.MIME[fmt]


def _str_list(value, max_items, max_len):
    if isinstance(value, (str, int, float)) and not isinstance(value, bool):
        value = [value]
    require(isinstance(value, list) and len(value) <= max_items)
    out = []
    for item in value:
        require(isinstance(item, (str, int)) and not isinstance(item, bool))
        text = str(item).strip()
        require(0 < len(text) <= max_len)
        out.append(text)
    return out


def normalize_meta(data, *, skip=()):
    out = {}
    for field, (max_items, max_len) in META_LIST.items():
        if field in data and field not in skip:
            require(data[field] is not None)
            out[field] = _str_list(data[field], max_items, max_len)
    for field, max_len in META_TEXT.items():
        if field in data and field not in skip:
            value = data[field]
            require(isinstance(value, str) and len(value.strip()) <= max_len)
            out[field] = value.strip()
    return out


def _pack_marker(name, raw):
    if not name.lower().endswith(".zip"):
        return False
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            names = [info.orig_filename for info in archive.filelist]
            return PACK_MARKER in names
    except zipfile.BadZipFile:
        return False


def asset_keys(row):
    keys = {row.get("assetId"), row.get("preview")}
    keys.update((row.get("maps") or {}).values())
    return {key for key in keys if isinstance(key, str) and len(key) == 64}


class Library:
    def __init__(self, state):
        self.home = Path(state) / "pose_libs"
        self.manifest = self.home / "user/manifests/library.json"
        self.blobs = self.home / "user/blobs/sha256"
        self.pending = self.home / "quarantine"

    def read(self):
        if not self.manifest.exists():
            return {"version": 1, "id": "user", "name": "User Library", "revision": 0, "poses": []}
        data = json.loads(self.manifest.read_bytes())
        require(data["version"] == 1 and isinstance(data["poses"], list))
        return data

    def save(self, data):
        data["revision"] += 1
        write(self.manifest, json.dumps(data, ensure_ascii=False).encode())
        return data

    def inspect(self, name, raw):
        token = secrets.token_hex(24)
        folder = self.pending / token
        now = int(time.time())
        with LOCK:
            pending = list(self.pending.glob("*"))
            for old in pending:
                if re.fullmatch("[a-f0-9]{48}", old.name) and old.stat().st_mtime < now - TTL:
                    shutil.rmtree(old)
            require(len(list(self.pending.glob("*"))) < 8, "Pending import limit")
            folder.mkdir(parents=True)
        try:
            if _pack_marker(name, raw):
                poses, extras = self._inspect_pack(name, raw, folder, now)
            else:
                poses, extras = self._inspect_entries(name, raw, folder, now)
            require(poses, "Empty library")
            batch = {"token": token, "revision": self.read()["revision"], "poses": poses, "expires": now + TTL}
            if extras:
                batch["assets"] = extras
            write(folder / "batch.json", json.dumps(batch).encode())
            return batch
        except Exception:
            shutil.rmtree(folder, ignore_errors=True)
            raise

    def _row_common(self, key, title, mime, now, fmt):
        return dict(id=key, name=title[:100], assetId=key, mime=mime, tags=[], favorite=False, format=fmt,
                    provenance=dict(source="user-import", sha256=key, importedAt=now,
                                    licenseDeclared="NOASSERTION", licenseConcluded="NOASSERTION",
                                    assetLicense="NOASSERTION", redistribution="unknown", userProvided=True,
                                    format=fmt))

    def _inspect_entries(self, name, raw, folder, now):
        rows = {}
        entries = list(unpack(name, raw))
        gallery = {PurePosixPath(n).stem for n, _ in entries if "img" in PurePosixPath(n).parts[:-1]}
        for filename, payload in entries:
            info, mime = inspect_entry(filename, payload)
            source = PurePosixPath(filename)
            if source.stem in gallery and mime.startswith("image/"):
                if {"thumbs", "preview"}.intersection(source.parts[:-1]):
                    continue
                if "img" in source.parts[:-1]:
                    info["format"] = "pose-gallery-img"
            key = digest(payload)
            title = PurePosixPath(filename).stem[:100]
            row = {**info, **self._row_common(
                key, title, mime, now,
                info.get("format", "image" if mime.startswith("image/") else "rig-v1"),
            )}
            if mime.startswith("image/"):
                kind = "depth" if "depth" in title.lower() else "pose"
                row.update(preview=key, maps={kind: key})
            rows[key] = row
            write(folder / key, payload)
        return list(rows.values()), {}

    def _inspect_pack(self, name, raw, folder, now):
        entries = {entry_name: payload for entry_name, payload in unpack(
            name, raw, max_entries=PACK_ENTRIES, max_total=PACK_TOTAL, max_file=FILE)}
        document = parse_json(entries[PACK_MARKER], max_bytes=4 << 20, max_items=1024)
        require(document.get("version") in PACK_VERSIONS, "Unsupported pose pack version")
        items = document.get("poses")
        require(isinstance(items, list) and 0 < len(items) <= PACK_ENTRIES, "Unsupported pose pack format")
        rows = {}
        root = PurePosixPath(PACK_MARKER).parent
        for item in items:
            require(isinstance(item, dict), "Unsupported pose pack format")
            identifier = item.get("id")
            title = item.get("name") or item.get("zh") or identifier
            require(isinstance(title, str) and title.strip() and len(title.strip()) <= 100,
                    "Unsupported pose pack format")
            control = item.get("control") if isinstance(item.get("control"), dict) else {}
            refs = {}
            for kind in ("pose", "depth"):
                ref = control.get(kind) or item.get("control_" + kind)
                if isinstance(ref, str) and ref.strip():
                    refs[kind] = ref.strip()
            require(refs, "Unsupported pose pack format")
            maps = {}
            preview = None
            preview_mime = None
            for kind, ref in refs.items():
                rel = PurePosixPath(ref.replace("\\", "/"))
                require(not rel.is_absolute() and ".." not in rel.parts, "Unsupported pose pack format")
                candidates = [str(root / rel), str(rel), str(PurePosixPath("resources") / rel)]
                source = next((candidate for candidate in candidates if candidate in entries), None)
                require(source is not None, "Unsupported pose pack format")
                _info, mime = inspect_entry(source, entries[source])
                require(mime.startswith("image/"), "Unsupported file type")
                key = digest(entries[source])
                maps[kind] = key
                if preview is None or kind == "pose":
                    preview = key
                    preview_mime = mime
                write(folder / key, entries[source])
            key = preview
            title = str(title).strip()[:100]
            row = self._row_common(key, title, preview_mime, now, "paintdeck-pack")
            meta = {}
            aliases = []
            for field in ("aliases", "triggers"):
                value = item.get(field)
                if isinstance(value, list):
                    aliases.extend(value)
                elif isinstance(value, str) and value.strip():
                    aliases.append(value)
                elif value is not None:
                    raise ValueError("Unsupported pose pack format")
            if aliases:
                meta["aliases"] = _str_list(aliases, 32, 64)
            for field, source_fields in (("acts", ("acts",)), ("stages", ("stages",)),
                                         ("variants", ("variants", "variants_zh")),
                                         ("pitfalls", ("pitfalls", "pitfalls_zh"))):
                value = next((item.get(key) for key in source_fields
                              if item.get(key) is not None), None)
                if value is not None:
                    meta[field] = _str_list(value, *META_LIST[field])
            if item.get("people") is not None:
                meta["people"] = _str_list(item["people"], *META_LIST["people"])
            if item.get("danbooru") is not None:
                meta["danbooru"] = _str_list(item["danbooru"], *META_LIST["danbooru"])
            if isinstance(item.get("category"), str) and item["category"].strip():
                meta["category"] = item["category"].strip()[:64]
            camera = " - ".join(str(item[key]).strip() for key in ("camera_en", "orientation")
                                if isinstance(item.get(key), str) and item[key].strip())
            if camera:
                meta["camera"] = camera[:256]
            hint = " ".join(str(item[key]).strip() for key in ("geometry_en", "brief_en")
                            if isinstance(item.get(key), str) and item[key].strip())
            if hint:
                meta["promptHint"] = hint[:1000]
            row.update(meta)
            row["preview"] = preview
            row["maps"] = maps
            row["provenance"].update(licenseDeclared="GPL-3.0", licenseConcluded="NOASSERTION",
                                     assetLicense="NOASSERTION", redistribution="unknown",
                                     userProvided=True, format="paintdeck-pack")
            rows.setdefault(key, row)
        return list(rows.values()), {}

    def commit(self, token):
        require(isinstance(token, str) and re.fullmatch("[a-f0-9]{48}", token))
        with LOCK:
            folder = self.pending / token
            require((folder / "batch.json").is_file(), "Unknown import")
            batch = json.loads((folder / "batch.json").read_bytes())
            current = self.read()
            require(batch["expires"] > time.time() and batch["revision"] == current["revision"],
                    "Expired import or changed revision")
            existing = {p["id"] for p in current["poses"]}
            known = set()
            for row in current["poses"]:
                known.update(asset_keys(row))
            validated = []
            for row in batch["poses"]:
                keys = asset_keys(row)
                require(keys and all(re.fullmatch("[a-f0-9]{64}", key) for key in keys))
                payloads = {}
                for key in keys:
                    payload = (folder / key).read_bytes()
                    require(digest(payload) == key)
                    payloads[key] = payload
                validated.append((row, payloads))
            for row, payloads in validated:
                for key, payload in payloads.items():
                    dest = self.blobs / key
                    if key not in known and (not dest.exists() or digest(dest.read_bytes()) != key):
                        write(dest, payload)
                    known.add(key)
                if row["id"] not in existing:
                    current["poses"].append(row)
            require(len(current["poses"]) <= 4096)
            if len(current["poses"]) != len(existing):
                self.save(current)
            shutil.rmtree(folder, ignore_errors=True)
            return current

    def patch(self, key, data):
        with LOCK:
            current = self.read()
            require(data.get("revision") == current["revision"], "Changed revision")
            row = next((p for p in current["poses"] if p["id"] == key), None)
            require(row, "Unknown item")
            for field in ("name", "favorite", "tags", "hidden"):
                if field in data:
                    value = data[field]
                    if field == "name":
                        require(isinstance(value, str) and 0 < len(value.strip()) <= 100)
                        value = value.strip()
                    elif field == "tags":
                        require(isinstance(value, list) and len(value) <= 32 and
                                all(isinstance(t, str) and 0 < len(t) <= 64 for t in value))
                    else:
                        require(isinstance(value, bool))
                    row[field] = value
            meta = normalize_meta(data)
            require(set(data) <= {"revision", "name", "favorite", "tags", "hidden", *META_FIELDS},
                    "Invalid pose library data")
            for field, value in meta.items():
                if field == "aliases" or value:
                    row[field] = value
                else:
                    row.pop(field, None)
            return self.save(current)

    def export(self):
        with LOCK:
            current = self.read()
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
                archive.writestr("manifest.json", json.dumps(current, ensure_ascii=False).encode())
                written = set()
                for row in current["poses"]:
                    for key in sorted(asset_keys(row)):
                        if key in written:
                            continue
                        path = self.blobs / key
                        require(path.is_file(), "Asset integrity error")
                        payload = path.read_bytes()
                        require(digest(payload) == key, "Asset integrity error")
                        archive.writestr("blobs/sha256/" + key, payload)
                        written.add(key)
            return buffer.getvalue()
