"""Dynamic WanGP processor catalog: discovery adapter, postprocess node params, validation and dispatch.

The sample catalog under fixtures/processors/ (``conftest.py``) is shared with the Vitest suite and the
Playwright E2E, so the SPA and the engine are checked against one contract. WanGP's own registries are
covered separately by the opt-in ``test_graph_processors_live.py``; the executor, discovery and HTTP API
in ``test_graph_processors_engine.py``.
"""
import json
from types import SimpleNamespace

import pytest

from wan2gp_studio.graph import processors as P
from wan2gp_studio.graph.ir import SCHEMA, validate_graph
from wan2gp_studio.graph.processors import ProcessorCatalog, postprocess_request, resolve_postprocess

SOURCE_TYPES = {"image": "input_image", "video": "input_video", "audio": "input_audio"}
# Imported as ``wan2gp_studio`` throughout: the plugin loads its own modules under that name, and a second
# import root (``plugins.wan2gp_studio``) would give the catalog its own, never injected, module state.


@pytest.fixture(autouse=True)
def _fresh_catalog():
    """No catalog provider or cached snapshot leaks from one test into the next."""
    P.set_catalog_provider(None)
    yield
    P.set_catalog_provider(None)


def _graph(postprocess_params, source="image"):
    """A source media node wired into the ``media`` input of one postprocess node."""
    return {"schema": SCHEMA, "name": "processors", "nodes": [
        {"id": "src", "type": SOURCE_TYPES[source], "params": {"path": f"source.{source}"}},
        {"id": "pp", "type": "postprocess", "params": postprocess_params},
    ], "edges": [{"id": "e1", "source": {"node": "src", "port": source}, "target": {"node": "pp", "port": "media"}}]}


def _resolve(params, catalog, **kwargs):
    return resolve_postprocess(params, catalog, **kwargs)


# -- catalog shape ---------------------------------------------------------------------------

def test_sample_catalog_covers_each_stage_and_weight_status(processor_catalog):
    assert {p["type"] for p in processor_catalog.processes} == set(P.PROCESS_TYPE_IDS)
    assert {p["weights"]["status"] for p in processor_catalog.processes} == {"installed", "missing", "not_required", "unknown"}
    assert [p["id"] for p in processor_catalog.for_type("spatial_upsampling")] == ["lanczos", "seedvr2", "ltx25_refine", "h3facerefine", "flashvsr"]
    assert processor_catalog.find("soundtrack", "mmaudio")["label"] == "MMAudio"
    assert processor_catalog.find("soundtrack", "rife") is None
    assert json.dumps(processor_catalog.as_dict())  # JSON-safe for the SPA


def test_from_dict_fills_optional_fields_and_drops_foreign_entries():
    catalog = ProcessorCatalog.from_dict({
        "source": "live",
        "processes": [
            {"id": "rife", "type": "temporal_upsampling"},
            {"id": "mesh", "type": "mesh_refiner"},
            {"type": "audio_edit"},
        ],
        "preprocessors": [{"id": "pose"}, "ignored"],
        "errors": ["warn"],
    })
    assert [(p["id"], p["type"]) for p in catalog.processes] == [("rife", "temporal_upsampling")]
    rife = catalog.find("temporal_upsampling", "rife")
    assert rife["label"] == "rife" and rife["status"] == "unknown" and rife["media"] == ["video"]
    assert rife["parameters"] == [] and rife["weights"] == {"status": "unknown", "missing": []}
    assert [p["id"] for p in catalog.preprocessors] == ["pose"]
    assert (catalog.source, catalog.errors) == ("live", ("warn",))
    assert ProcessorCatalog.from_dict(None).source == "none"


# -- serialized values -----------------------------------------------------------------------

@pytest.mark.parametrize("value, expected", [
    ("seedvr2", ("seedvr2", None)),  # a known id is never split
    ("dlss5", ("dlss5", None)),
    ("SeedVR2 * 4", ("seedvr2", 4.0)),
    ("lanczos*1.5", ("lanczos", 1.5)),
    ("lanczos2", ("lanczos", 2.0)),  # the formerly concatenated encoding
    ("rife4", ("rife", 4.0)),
    ("lanczos1.5", ("lanczos", 1.5)),
    ("flashvsr*2", ("flashvsr", 2.0)),
    ("unknown7", ("unknown7", None)),
    ("rife*fast", ("rife*fast", None)),
    ("", ("", None)),
])
def test_split_method_value(processor_catalog, value, expected):
    scaled = [p["id"] for p in processor_catalog.processes if p["type"] in ("spatial_upsampling", "temporal_upsampling")]
    assert P.split_method_value(value, scaled) == expected


# -- resolving node params -------------------------------------------------------------------

def test_resolve_canonical_params_and_build_the_wangp_value(processor_catalog):
    resolved, problems = _resolve({"process_type": "spatial_upsampling", "method": "seedvr2", "parameters": {"multiplier": 4}}, processor_catalog)
    assert problems == []
    assert (resolved.process_id, resolved.value, resolved.legacy) == ("seedvr2", "seedvr2*4", False)
    assert resolved.parameters["multiplier"] == 4.0 and resolved.parameters["prompt"] == ""


def test_resolve_legacy_values_and_top_level_keys(processor_catalog):
    resolved, problems = _resolve({"process_type": "spatial_upsampling", "method": "lanczos2"}, processor_catalog)
    assert problems == [] and (resolved.process_id, resolved.value) == ("lanczos", "lanczos*2")
    # A ComfyUI import: the multiplier the node declared wins over the one glued into the method.
    resolved, problems = _resolve({"process_type": "temporal_upsampling", "method": "rife4", "parameters": {"multiplier": 2}}, processor_catalog)
    assert problems == [] and resolved.value == "rife*2"
    resolved, problems = _resolve({"process_type": "soundtrack", "method": "mmaudio", "prompt": "ocean waves"}, processor_catalog)
    assert problems == [] and resolved.parameters["prompt"] == "ocean waves" and resolved.value == "mmaudio"
    resolved, problems = _resolve({"process_type": "voice_replacement", "method": "seedvc_one_speaker", "replace_voice_sample": "voice.wav"}, processor_catalog)
    assert problems == [] and resolved.parameters == {"voice_sample": "voice.wav"}
    # The slot name itself served as the method key before ``params.method`` existed.
    resolved, problems = _resolve({"process_type": "spatial_upsampling", "spatial_upsampling": "seedvr2*4"}, processor_catalog)
    assert problems == [] and (resolved.process_id, resolved.value) == ("seedvr2", "seedvr2*4")


def test_resolve_applies_the_processor_default_scale(processor_catalog):
    resolved, _ = _resolve({"process_type": "spatial_upsampling", "method": "seedvr2"}, processor_catalog)
    assert (resolved.value, resolved.parameters["multiplier"]) == ("seedvr2*2", 2.0)
    assert _resolve({"process_type": "spatial_upsampling", "method": "ltx25_refine"}, processor_catalog)[0].value == "ltx25_refine*1"
    # A scale glued into a legacy value is kept when the processor allows it.
    assert _resolve({"process_type": "spatial_upsampling", "method": "lanczos4"}, processor_catalog)[0].value == "lanczos*4"


@pytest.mark.parametrize("params, fragment", [
    ({"process_type": "spatial_upsampling", "method": "nope"}, "unknown spatial_upsampling processor 'nope'; available: lanczos, seedvr2"),
    ({"process_type": "spatial_upsampling", "method": "flashvsr"}, "processor 'flashvsr' is disabled: FlashVSR needs an NVIDIA RTX GPU"),
    ({"process_type": "spatial_upsampling"}, "no processor selected (params.method)"),
    ({"process_type": "hologram", "method": "x"}, "unsupported process_type 'hologram'"),
    ({"process_type": "spatial_upsampling", "method": "seedvr2", "parameters": {"multiplier": 3}}, "multiplier must be one of: 1, 1.5, 2, 4"),
    ({"process_type": "spatial_upsampling", "method": "seedvr2", "parameters": {"multiplier": "big"}}, "multiplier must be a number"),
    ({"process_type": "spatial_upsampling", "method": "seedvr2", "parameters": {"strength": 1}}, "unsupported parameter 'strength'"),
    ({"process_type": "spatial_upsampling", "method": "seedvr2", "parameters": "x=1"}, "parameters must be an object"),
    ({"process_type": "voice_replacement", "method": "seedvc_one_speaker"}, "Voice sample is required"),
    ({"process_type": "soundtrack", "method": "mmaudio", "parameters": {"seed": 1.5}}, "Seed must be an integer"),
    ({"process_type": "spatial_upsampling", "method": "h3facerefine", "parameters": {"face_count": 0}}, "Faces must be at least 1"),
    ({"process_type": "spatial_upsampling", "method": "h3facerefine", "parameters": {"face_count": "2", "face_strength": 2}}, "Face strength must be at most 1"),
    ({"process_type": "soundtrack", "method": "mmaudio", "parameters": {"prompt": 5}}, "Prompt must be a string"),
    ({"process_type": "spatial_upsampling", "method": "h3facerefine", "parameters": {"reference_images": "a.png"}}, "Reference images must be an array"),
])
def test_resolve_reports_processor_and_parameter_problems(processor_catalog, params, fragment):
    _resolved, problems = _resolve(params, processor_catalog)
    assert len(problems) == 1 and fragment in problems[0]


def test_resolve_coerces_parameters_and_fills_defaults(processor_catalog):
    params = {"process_type": "spatial_upsampling", "method": "h3facerefine", "parameters": {"face_count": "2", "prompt": " sharp "}}
    resolved, problems = _resolve(params, processor_catalog)
    assert problems == []
    assert resolved.parameters == {"face_count": 2, "face_strength": 0.5, "prompt": "sharp", "reference_images": []}
    params = {"process_type": "spatial_upsampling", "method": "ltx25_refine", "parameters": {"refine_gentle": "false", "refine_tiles_per_call": "4"}}
    resolved, problems = _resolve(params, processor_catalog)
    assert problems == []
    assert resolved.parameters == {"multiplier": 1.0, "refine_prompt": "", "refine_gentle": False, "refine_tiles_per_call": 4}


def test_resolve_without_a_catalog_passes_params_through(processor_catalog):
    empty = ProcessorCatalog(source="none")
    resolved, problems = _resolve({"process_type": "temporal_upsampling", "method": "rife4", "parameters": {"custom": 1}}, empty)
    assert problems == [] and resolved.legacy is True
    assert (resolved.process_id, resolved.value, resolved.parameters) == ("rife4", "rife4", {"custom": 1})
    # The methods the executor used to fall back to are kept where nothing can be discovered.
    assert _resolve({"process_type": "spatial_upsampling"}, empty)[0].value == "lanczos2"
    assert _resolve({"process_type": "soundtrack"}, empty)[0].value == "mmaudio"
    # A stage the catalog does know is still checked when another one has nothing registered.
    sparse = ProcessorCatalog(processes=tuple(p for p in processor_catalog.processes if p["type"] == "soundtrack"))
    assert _resolve({"process_type": "spatial_upsampling", "method": "nope"}, sparse)[1] == []
    assert _resolve({"process_type": "soundtrack", "method": "nope"}, sparse)[1]


# -- graph validation ------------------------------------------------------------------------

def test_validate_graph_checks_postprocess_nodes_against_the_catalog(processor_catalog):
    ok = validate_graph(_graph({"process_type": "spatial_upsampling", "method": "lanczos2"}), processor_catalog=processor_catalog)
    assert ok["ok"], ok["errors"]
    bad = validate_graph(_graph({"process_type": "spatial_upsampling", "method": "nope"}), processor_catalog=processor_catalog)
    assert bad["ok"] is False
    assert bad["errors"] == ["Postprocess node pp: unknown spatial_upsampling processor 'nope'; available: lanczos, seedvr2, ltx25_refine, h3facerefine, flashvsr"]
    # Without a catalog the node is only checked structurally (headless sessions, direct IR use).
    assert validate_graph(_graph({"process_type": "spatial_upsampling", "method": "nope"}))["ok"] is True


def test_validate_graph_matches_the_processor_to_the_media_feeding_it(processor_catalog):
    video_only = validate_graph(_graph({"process_type": "spatial_upsampling", "method": "ltx25_refine"}, source="image"), processor_catalog=processor_catalog)
    assert video_only["errors"] == ["Postprocess node pp: 'LTX 2.5 Detail Refiner' does not process images"]
    assert validate_graph(_graph({"process_type": "spatial_upsampling", "method": "lanczos"}, source="image"), processor_catalog=processor_catalog)["ok"]
    assert validate_graph(_graph({"process_type": "audio_edit", "method": "remove_vocals"}, source="audio"), processor_catalog=processor_catalog)["ok"]
    # An unconnected media input leaves the media kind open.
    graph = {"schema": SCHEMA, "name": "g", "edges": [], "nodes": [
        {"id": "pp", "type": "postprocess", "params": {"process_type": "spatial_upsampling", "method": "ltx25_refine"}},
    ]}
    assert validate_graph(graph, processor_catalog=processor_catalog)["ok"]


def test_validate_graph_accepts_an_audio_input_as_the_soundtrack_source(processor_catalog):
    graph = _graph({"process_type": "soundtrack", "method": "custom"}, source="video")
    audio_edge = {"id": "e2", "source": {"node": "music", "port": "audio"}, "target": {"node": "pp", "port": "audio"}}
    graph["nodes"].append({"id": "music", "type": "input_audio", "params": {"path": "music.wav"}})
    graph["edges"].append(audio_edge)
    assert validate_graph(graph, processor_catalog=processor_catalog)["ok"]
    graph["edges"].remove(audio_edge)
    assert validate_graph(graph, processor_catalog=processor_catalog)["errors"] == ["Postprocess node pp: Audio source is required"]


# -- dispatch --------------------------------------------------------------------------------

def test_media_request_puts_declared_parameters_in_the_slot_dictionary(processor_catalog):
    params = {"process_type": "spatial_upsampling", "method": "ltx25_refine", "parameters": {"refine_prompt": "crisp", "refine_tiles_per_call": 4}}
    resolved, _ = _resolve(params, processor_catalog)
    assert postprocess_request(resolved, source="in.mp4") == ("submit_media_postprocessing", {
        "media_source": "in.mp4", "spatial_upsampling": "ltx25_refine*1",
        "spatial_postprocessing_parameters": {"refine_prompt": "crisp", "refine_gentle": True, "refine_tiles_per_call": 4},
        "return_media": True,
    })
    resolved, _ = _resolve({"process_type": "temporal_upsampling", "method": "rife", "parameters": {"multiplier": 3}}, processor_catalog)
    method, request = postprocess_request(resolved, source="in.mp4", references=["unused.png"])
    assert method == "submit_media_postprocessing"
    assert (request["temporal_upsampling"], request["temporal_postprocessing_parameters"]) == ("rife*3", {})
    assert "postprocessing_reference_images" not in request  # RIFE declares no images parameter


def test_media_request_routes_images_to_the_shared_reference_images_input(processor_catalog):
    params = {"process_type": "spatial_upsampling", "method": "h3facerefine", "parameters": {"face_count": 2, "reference_images": ["typed.png", "wired.png"]}}
    resolved, problems = _resolve(params, processor_catalog)
    assert problems == []
    request = postprocess_request(resolved, source="in.mp4", references=["wired.png"])[1]
    assert request["postprocessing_reference_images"] == ["wired.png", "typed.png"]  # wired first, each file once
    assert request["spatial_postprocessing_parameters"] == {"face_count": 2, "face_strength": 0.5, "prompt": ""}


def test_audio_requests_follow_the_wangp_settings(processor_catalog):
    params = {"process_type": "soundtrack", "method": "mmaudio", "parameters": {"prompt": "rain", "negative_prompt": "music", "seed": 7}}
    resolved, problems = _resolve(params, processor_catalog)
    assert problems == []
    assert postprocess_request(resolved, source="in.mp4", audio="wired.wav") == ("submit_audio_remux", {
        "video_source": "in.mp4", "postprocess_audio": "mmaudio", "audio_source": "wired.wav",
        "postprocess_audio_prompt": "rain", "postprocess_audio_neg_prompt": "music", "seed": 7, "return_media": True,
    })
    resolved, _ = _resolve({"process_type": "soundtrack", "method": "mmaudio"}, processor_catalog)
    assert postprocess_request(resolved, source="in.mp4")[1]["audio_source"] is None
    resolved, _ = _resolve({"process_type": "soundtrack", "method": "custom", "parameters": {"audio_source": "typed.wav"}}, processor_catalog, audio_connected=True)
    assert postprocess_request(resolved, source="in.mp4")[1]["audio_source"] == "typed.wav"
    resolved, _ = _resolve({"process_type": "voice_replacement", "method": "seedvc_one_speaker", "parameters": {"voice_sample": "voice.wav"}}, processor_catalog)
    assert postprocess_request(resolved, source="in.mp4") == ("submit_audio_remux", {
        "video_source": "in.mp4", "postprocess_audio": "seedvc_one_speaker",
        "replace_voice_sample": "voice.wav", "replace_voice_sample2": None, "return_media": True,
    })
    resolved, _ = _resolve({"process_type": "audio_edit", "method": "remove_vocals"}, processor_catalog)
    assert postprocess_request(resolved, source="song.wav") == ("submit_audio_postprocessing", {
        "audio_source": "song.wav", "postprocess_audio": "remove_vocals",
        "replace_voice_sample": None, "replace_voice_sample2": None, "return_media": True,
    })


def test_legacy_request_keeps_extras_as_task_settings():
    resolved, _ = _resolve({"process_type": "temporal_upsampling", "method": "rife4", "parameters": {"multiplier": 4, "custom": 1}}, ProcessorCatalog())
    assert postprocess_request(resolved, source="in.mp4") == (
        "submit_media_postprocessing", {"media_source": "in.mp4", "temporal_upsampling": "rife4", "custom": 1, "return_media": True},
    )
    resolved, _ = _resolve({"process_type": "soundtrack", "method": "mmaudio"}, ProcessorCatalog())
    with pytest.raises(RuntimeError, match="does not support submit_audio_remux"):
        P.submit_postprocess(SimpleNamespace(), resolved, source="in.mp4")


def test_postprocess_source_prefers_the_connected_media_input():
    params = {"process_type": "audio_edit", "method": "remove_vocals", "audio_source": "typed.wav"}
    assert P.postprocess_source(params, {"media": ["wired.wav"]}) == "wired.wav"
    assert P.postprocess_source(params, {"media": []}) == "typed.wav"
    assert P.postprocess_source({"media_source": " clip.mp4 "}, {}) == "clip.mp4"
    assert P.postprocess_source({}, {}) == ""
