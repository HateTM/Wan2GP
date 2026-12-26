"""The processor catalog at work: graph executor, discovery adapter and cache, preprocessors and HTTP API.

Uses the sample-catalog fixtures of ``conftest.py`` and the graph helper of ``test_graph_processors.py``.
"""
import json
import sys
from types import ModuleType, SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from test_graph_processors import _graph
from wan2gp_studio.graph import processors as P
from wan2gp_studio.graph.executor import execute_graph
from wan2gp_studio.graph.processors import ProcessorCatalog
from wan2gp_studio.graph.processors import catalog as catalog_module
from wan2gp_studio.graph.processors import preprocessors as preprocessor_module
from wan2gp_studio.plugin import WanGPStudioPlugin


@pytest.fixture(autouse=True)
def _fresh_catalog():
    """No catalog provider or cached snapshot leaks from one test into the next."""
    P.set_catalog_provider(None)
    yield
    P.set_catalog_provider(None)

# -- executor --------------------------------------------------------------------------------

class _DoneJob:
    def __init__(self, files):
        self.done = True
        self._result = SimpleNamespace(success=True, cancelled=False, errors=[], generated_files=files)

    def result(self, timeout=None):
        return self._result


class _PostprocessSession:
    def __init__(self, tmp_path):
        self.calls = []
        self._out = tmp_path / "out.png"
        self._out.write_bytes(b"png")

    def _record(self, name, kwargs):
        self.calls.append((name, kwargs))
        return _DoneJob([str(self._out)])

    def submit_media_postprocessing(self, media_source, **kwargs):
        return self._record("submit_media_postprocessing", {"media_source": media_source, **kwargs})

    def submit_audio_remux(self, video_source, **kwargs):
        return self._record("submit_audio_remux", {"video_source": video_source, **kwargs})

    def submit_audio_postprocessing(self, audio_source, **kwargs):
        return self._record("submit_audio_postprocessing", {"audio_source": audio_source, **kwargs})


def test_executor_dispatches_a_legacy_postprocess_node_through_the_catalog(tmp_path, injected_processor_catalog):
    source = tmp_path / "frame.png"
    source.write_bytes(b"png")
    session = _PostprocessSession(tmp_path)
    graph = _graph({"process_type": "spatial_upsampling", "method": "lanczos2"})
    graph["nodes"][0]["params"]["path"] = str(source)
    result = execute_graph(session, graph, output_root=tmp_path / "out")
    assert result.outputs == [str(tmp_path / "out.png")]
    assert session.calls == [("submit_media_postprocessing", {
        "media_source": str(source), "spatial_upsampling": "lanczos*2", "spatial_postprocessing_parameters": {}, "return_media": True,
    })]


def test_executor_refuses_an_unknown_processor_before_calling_wangp(tmp_path, injected_processor_catalog):
    source = tmp_path / "frame.png"
    source.write_bytes(b"png")
    session = _PostprocessSession(tmp_path)
    graph = _graph({"process_type": "spatial_upsampling", "method": "nope"})
    graph["nodes"][0]["params"]["path"] = str(source)
    with pytest.raises(ValueError, match="Postprocess node pp: unknown spatial_upsampling processor 'nope'"):
        execute_graph(session, graph, output_root=tmp_path / "out")
    assert session.calls == []


def test_executor_keeps_the_legacy_behaviour_when_headless(tmp_path):
    source = tmp_path / "clip.mp4"
    source.write_bytes(b"mp4")
    session = _PostprocessSession(tmp_path)
    graph = _graph({"process_type": "temporal_upsampling", "method": "rife4"}, source="video")
    graph["nodes"][0]["params"]["path"] = str(source)
    execute_graph(session, graph, output_root=tmp_path / "out")
    assert session.calls[0][1]["temporal_upsampling"] == "rife4"


# -- discovery adapter and cache -------------------------------------------------------------

_RAW = {
    "video": [
        {"id": "lanczos", "type": "spatial_upsampling", "label": "Lanczos", "parameters": [{"name": "multiplier", "type": "number", "enum": [2.0, 4.0]}], "status": "unknown"},
        {"id": "flashvsr", "type": "spatial_upsampling", "label": "FlashVSR", "parameters": [], "status": "disabled", "reason_disabled": "needs RTX"},
        {"id": "rife", "type": "temporal_upsampling", "label": "RIFE", "parameters": [{"name": "multiplier", "type": "number", "enum": (2.0, 4.0)}], "status": "unknown"},
        {"id": "custom", "type": "soundtrack", "label": "Custom", "parameters": [{"name": "audio_media_id", "type": "string", "required": True}], "status": "unknown"},
        {"id": "seedvc_one_speaker", "type": "voice_replacement", "label": "SeedVC", "parameters": [], "status": "enabled"},
    ],
    "image": [
        {"id": "coz", "type": "spatial_upsampling", "label": "Chain-of-Zoom", "parameters": [], "status": "unknown"},
        {"id": "lanczos", "type": "spatial_upsampling", "label": "Lanczos", "parameters": [], "status": "unknown"},
    ],
    "audio": [
        {"id": "seedvc_one_speaker", "type": "audio_edit", "label": "SeedVC", "parameters": [], "status": "enabled"},
        {"id": "mesh", "type": "mesh_refiner", "label": "Mesh", "parameters": [], "status": "enabled"},
    ],
}


def _fake_core(monkeypatch, missing_files):
    """A stand-in for ``postprocessing.catalog`` whose handlers declare one weight file each."""
    spatial = SimpleNamespace(
        default_multiplier_for_method=lambda method: 2.0,
        download_defs_for_value=lambda value: [{"fileList": [[value]]}],
    )
    temporal = SimpleNamespace(find_temporal_upsampler_by_method=lambda method: SimpleNamespace(query_download_defs=lambda **kw: [{"fileList": [[method]]}]))
    audio = SimpleNamespace(find_processor=lambda method: SimpleNamespace(query_download_def=lambda **kw: None))
    core = SimpleNamespace(
        query_processes=lambda media, enabled_only=True: _RAW[media],
        build_process_value=lambda process, parameters: f"{process['id']}*{int(parameters['multiplier'])}",
        spatial_upsamplers=spatial, temporal_upsamplers=temporal, audio_processors=audio,
    )
    monkeypatch.setattr(
        P.host, "missing_weight_files",
        lambda defs: [name for definition in defs for name in definition["fileList"][0] if name in missing_files],
    )
    return core


def test_collect_processes_adapts_the_wangp_discovery_to_graph_nodes(monkeypatch):
    errors = []
    processes = catalog_module._collect_processes(_fake_core(monkeypatch, {"lanczos*2"}), errors)
    by_key = {(p["type"], p["id"]): p for p in processes}
    assert errors == []
    # Stage order follows the menu, then WanGP's own order; 3D-only processors are left out.
    assert [p["id"] for p in processes] == ["lanczos", "flashvsr", "coz", "rife", "custom", "seedvc_one_speaker", "seedvc_one_speaker"]
    # A processor shared by media kinds is merged; the same method can serve two stages.
    assert by_key["spatial_upsampling", "lanczos"]["media"] == ["video", "image"]
    assert by_key["spatial_upsampling", "coz"]["media"] == ["image"]
    assert {("voice_replacement", "seedvc_one_speaker"), ("audio_edit", "seedvc_one_speaker")} <= set(by_key)
    # Deepy's media ids become the audio file inputs of a graph node.
    custom_parameter = by_key["soundtrack", "custom"]["parameters"][0]
    assert (custom_parameter["name"], custom_parameter["media_type"]) == ("audio_source", "audio")
    # Availability, scale and weights.
    flashvsr = by_key["spatial_upsampling", "flashvsr"]
    assert (flashvsr["status"], flashvsr["reason_disabled"]) == ("disabled", "needs RTX")
    assert by_key["spatial_upsampling", "lanczos"]["default_multiplier"] == 2.0
    assert by_key["spatial_upsampling", "lanczos"]["weights"] == {"status": "missing", "missing": ["lanczos*2"]}
    assert by_key["temporal_upsampling", "rife"]["weights"] == {"status": "installed", "missing": []}
    assert by_key["soundtrack", "custom"]["weights"] == {"status": "not_required", "missing": []}
    assert "default_multiplier" not in by_key["spatial_upsampling", "coz"]  # no scale declared
    assert json.dumps(processes)  # plain JSON data for the SPA


def test_collect_processes_survives_a_failing_registry(monkeypatch):
    def _broken(media, enabled_only=True):
        raise RuntimeError("broken")

    core = _fake_core(monkeypatch, set())
    core.query_processes = _broken
    errors = []
    assert catalog_module._collect_processes(core, errors) == []
    assert len(errors) == 3 and "broken" in errors[0]


def test_live_catalog_is_not_read_in_a_headless_process(monkeypatch):
    monkeypatch.setattr(P.host, "host_loaded", lambda: False)
    monkeypatch.setattr(P.host, "postprocessing_catalog", lambda: pytest.fail("the host registries must not be imported"))
    catalog = P.collect_live_catalog()
    assert (catalog.source, catalog.processes, catalog.preprocessors) == ("none", (), ())


def test_collect_live_catalog_reports_a_broken_registry_instead_of_raising(monkeypatch):
    monkeypatch.setattr(P.host, "host_loaded", lambda: True)

    def _broken():
        raise ImportError("no torch")

    monkeypatch.setattr(P.host, "postprocessing_catalog", _broken)
    catalog = P.collect_live_catalog()
    assert catalog.source == "error" and catalog.errors == ("ImportError: no torch",)


def test_get_catalog_caches_the_live_snapshot_and_keeps_the_last_good_one(monkeypatch):
    live = ProcessorCatalog(source="live", processes=ProcessorCatalog.from_dict({"processes": _RAW["video"]}).processes)
    builds = []

    def collect():
        builds.append(1)
        return live

    monkeypatch.setattr(catalog_module, "collect_live_catalog", collect)
    assert P.get_catalog() is live and P.get_catalog() is live
    assert len(builds) == 1  # rebuilt only after the TTL
    assert P.get_catalog(refresh=True) is live and len(builds) == 2
    monkeypatch.setattr(catalog_module, "collect_live_catalog", lambda: ProcessorCatalog(source="error", errors=("boom",)))
    assert P.get_catalog(refresh=True) is live  # a failed refresh keeps the previous live snapshot
    monkeypatch.setattr(catalog_module, "collect_live_catalog", lambda: pytest.fail("an injected provider bypasses discovery"))
    P.set_catalog_provider(lambda: live)
    assert P.get_catalog() is live


def test_collect_preprocessors_reports_weight_status(monkeypatch):
    monkeypatch.setattr(P.host, "host_loaded", lambda: True)
    weights = {"pose": "pose/dw-ll_ucoco_384_fp16.safetensors", "depth": "depth/depth_anything_v2_vitl.pth"}

    def download_def(kind, server_config=None):
        return {"kind": kind} if kind in weights else None

    module = ModuleType("preprocessing.processors")
    module.query_preprocessor_download_def = download_def
    monkeypatch.setitem(sys.modules, "preprocessing.processors", module)
    monkeypatch.setitem(sys.modules, "wgp", SimpleNamespace(processes_names={"pose": "Open Pose (host)"}, server_config={"depth_anything_v2_variant": "vitl"}))
    asked = []

    def missing_files(definition):
        asked.append(definition["kind"]) if definition else None
        return [weights["depth"]] if definition and definition["kind"] == "depth" else []

    monkeypatch.setattr(P.host, "missing_weight_files", missing_files)
    entries, errors = preprocessor_module.collect_preprocessors()
    assert errors == []
    assert [(e["id"], e["label"], e["weights"]["status"]) for e in entries] == [
        ("pose", "Open Pose (host)", "installed"), ("depth", "Depth Mask", "missing"), ("canny", "Canny Edges", "not_required"),
        ("scribble", "Shapes", "not_required"), ("flow", "Flow Map", "not_required"), ("gray", "Gray Levels", "not_required"),
    ]
    assert entries[1]["weights"]["missing"] == ["depth/depth_anything_v2_vitl.pth"]
    assert entries[0]["generation_only"] is True and entries[0]["media"] == ["video", "image"]
    # Only the preprocessors that declare weights are looked up on disk.
    assert asked == ["pose", "depth"]


def test_host_is_loaded_only_once_processors_are_registered(monkeypatch):
    # Deepy's engine imports the registry modules in every process, headless ones included.
    empty = ModuleType("postprocessing.spatial_upsamplers")
    empty.upsampler_handlers = lambda: []
    monkeypatch.setitem(sys.modules, "postprocessing.spatial_upsamplers", empty)
    assert P.host.registered_processors() == 0 and P.host.host_loaded() is False
    populated = ModuleType("postprocessing.audio_processors")
    populated.processor_handlers = lambda **kwargs: [object(), object()]
    monkeypatch.setitem(sys.modules, "postprocessing.audio_processors", populated)
    assert P.host.registered_processors() == 2 and P.host.host_loaded() is True


# -- HTTP API --------------------------------------------------------------------------------

class _CatalogSession:
    def list_model_defs(self, **kwargs):
        return [{"model_type": "fake_img", "name": "Fake Image", "image_outputs": True}]

    def list_model_metadata(self, **kwargs):
        return [{"model_type": "fake_img", "name": "Fake Image", "main_output": ["image"], "inputs": ["text"]}]


def _client(tmp_path, monkeypatch) -> TestClient:
    monkeypatch.setenv("STUDIO_PLUGINS_ROOT", str(tmp_path / "plugins-root"))
    plugin = WanGPStudioPlugin()
    plugin.server_config = {
        "image_save_path": str(tmp_path / "images"), "save_path": str(tmp_path / "videos"),
        "workspaces_dir": str(tmp_path / "workspaces"),
    }
    plugin._get_session = lambda: _CatalogSession()
    return TestClient(plugin.create_web_app())


def test_graph_api_exposes_the_processor_catalog(tmp_path, monkeypatch, injected_processor_catalog, processor_catalog):
    client = _client(tmp_path, monkeypatch)
    assert client.get("/api/graph/processors").json() == processor_catalog.as_dict()
    assert client.get("/api/graph/catalog").json()["processors"] == processor_catalog.as_dict()
    assert client.get("/api/graph/processors?refresh=true").json()["processes"][0]["id"] == "lanczos"


def test_graph_api_validates_postprocess_nodes_with_the_catalog(tmp_path, monkeypatch, injected_processor_catalog):
    client = _client(tmp_path, monkeypatch)
    good = client.post("/api/graph/validate", json={"graph": _graph({"process_type": "spatial_upsampling", "method": "lanczos2"})})
    assert good.status_code == 200 and good.json()["ok"] is True
    bad = client.post("/api/graph/validate", json={"graph": _graph({"process_type": "spatial_upsampling", "method": "nope"})})
    assert bad.json()["ok"] is False and "unknown spatial_upsampling processor 'nope'" in bad.json()["errors"][0]


def test_graph_api_falls_back_cleanly_when_headless(tmp_path, monkeypatch):
    monkeypatch.setattr(P.host, "host_loaded", lambda: False)
    monkeypatch.setattr(P.host, "postprocessing_catalog", lambda: pytest.fail("the host registries must not be imported"))
    client = _client(tmp_path, monkeypatch)
    body = client.get("/api/graph/catalog").json()["processors"]
    assert (body["source"], body["processes"], [t["id"] for t in body["process_types"]]) == ("none", [], list(P.PROCESS_TYPE_IDS))
    legacy = client.post("/api/graph/validate", json={"graph": _graph({"process_type": "temporal_upsampling", "method": "rife4"})})
    assert legacy.json()["ok"] is True
    bogus = client.post("/api/graph/validate", json={"graph": _graph({"process_type": "bogus"})})
    assert bogus.json()["ok"] is False and "unsupported process_type 'bogus'" in bogus.json()["errors"][0]
