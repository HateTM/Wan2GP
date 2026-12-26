"""Opt-in check of the processor catalog against WanGP's real registries.

Set ``WAN2GP_STUDIO_LIVE_PROCESSORS=1`` to run: it imports torch and registers every built-in handler
(declarations only, nothing is downloaded or loaded), which takes about half a minute, so the default
suite leaves it out. Run it after updating WanGP or the discovery adapter.

    env_uv/Scripts/python.exe -m pytest plugins/wan2gp_studio/tests/test_graph_processors_live.py -q
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from wan2gp_studio.graph import processors as P
from wan2gp_studio.graph.processors import preprocessors as preprocessor_module

pytestmark = pytest.mark.skipif(
    not os.environ.get("WAN2GP_STUDIO_LIVE_PROCESSORS"),
    reason="set WAN2GP_STUDIO_LIVE_PROCESSORS=1 to read WanGP's real registries",
)

REPO_ROOT = Path(__file__).resolve().parents[3]

#: Runs in a fresh interpreter so the heavy imports and the registered handlers never reach the test process.
PROBE = r"""
import ast, inspect, json
from shared.utils import files_locator as fl
from postprocessing import catalog as core, spatial_upsamplers, temporal_upsamplers, audio_processors
from preprocessing import processors as control
spatial_upsamplers.register_spatial_upsamplers({}, fl)
temporal_upsamplers.register_temporal_upsamplers({}, fl)
audio_processors.register_audio_processors({}, fl)
from wan2gp_studio.graph import processors as P
catalog = P.collect_live_catalog()
handled = sorted({node.value for node in ast.walk(ast.parse(inspect.getsource(control.get_preprocessor)))
                  if isinstance(node, ast.Constant) and isinstance(node.value, str)})
core_types = sorted(value for name, value in vars(core).items() if name.startswith("PROCESS_TYPE_"))
print("@@@" + json.dumps({"catalog": catalog.as_dict(), "core_types": core_types, "handled": handled}))
"""


@pytest.fixture(scope="module")
def live() -> dict:
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(REPO_ROOT / "plugins"), str(REPO_ROOT)]), "PYTHONIOENCODING": "utf-8"}
    completed = subprocess.run([sys.executable, "-c", PROBE], cwd=REPO_ROOT, env=env, capture_output=True, text=True, timeout=900)
    assert completed.returncode == 0, completed.stderr[-2000:]
    return next(json.loads(line[3:]) for line in completed.stdout.splitlines() if line.startswith("@@@"))


def test_live_catalog_matches_wangp_discovery(live):
    body = live["catalog"]
    assert (body["source"], body["errors"]) == ("live", [])
    assert {t["id"] for t in body["process_types"]} == set(live["core_types"])  # the stages are WanGP's own
    processes = {(p["type"], p["id"]): p for p in body["processes"]}
    assert len(processes) >= 15
    assert {p["type"] for p in processes.values()} == set(P.PROCESS_TYPE_IDS)
    assert processes["spatial_upsampling", "lanczos"]["media"] == ["video", "image"]  # merged across media kinds
    assert ("voice_replacement", "seedvc_one_speaker") in processes and ("audio_edit", "seedvc_one_speaker") in processes
    for process in processes.values():
        assert {"id", "type", "label", "description", "media", "status", "parameters", "weights"} <= set(process)
        assert process["status"] in ("enabled", "unknown", "disabled")
        assert process["weights"]["status"] in ("installed", "missing", "not_required", "unknown")
    assert processes["spatial_upsampling", "lanczos"]["weights"] == {"status": "not_required", "missing": []}
    assert processes["spatial_upsampling", "lanczos"]["default_multiplier"] == 2.0
    # Handlers declaring parameters expose them with their scales and controls.
    refiner = processes["spatial_upsampling", "taomaterefvsr"]["parameters"]
    assert refiner[0]["name"] == "multiplier" and 2.0 in refiner[0]["enum"]
    assert {p["name"] for p in refiner[1:]} >= {"prompt", "reference_images", "refvsr_strength"}
    assert processes["soundtrack", "mmaudio"]["parameters"][0]["name"] == "prompt"  # not a Deepy media id


def test_live_catalog_resolves_values_with_the_real_handlers(live):
    catalog = P.ProcessorCatalog.from_dict(live["catalog"])
    # Without a scale the handler's own default applies (DLSS 5 re-renders at x1 by default).
    dlss_default = catalog.find("spatial_upsampling", "dlss5")["default_multiplier"]
    for params, expected in (
        ({"process_type": "spatial_upsampling", "method": "lanczos2"}, "lanczos*2"),
        ({"process_type": "temporal_upsampling", "method": "rife4"}, "rife*4"),
        ({"process_type": "spatial_upsampling", "method": "seedvr2", "parameters": {"multiplier": 4}}, "seedvr2*4"),
        ({"process_type": "spatial_upsampling", "method": "SeedVR2*1.5"}, "seedvr2*1.5"),
        ({"process_type": "spatial_upsampling", "method": "dlss5"}, f"dlss5*{int(dlss_default)}"),  # an id that ends with a digit
        ({"process_type": "soundtrack", "method": "mmaudio", "prompt": "rain"}, "mmaudio"),
    ):
        resolved, problems = P.resolve_postprocess(params, catalog)
        assert problems == [], (params, problems)
        assert resolved.value == expected, params
    resolved, problems = P.resolve_postprocess({"process_type": "spatial_upsampling", "method": "flux_pid(1.5)"}, catalog)
    assert problems == [] and resolved.value == "flux_pid(1.5)*4"


def test_every_guide_preprocessor_is_one_wangp_can_run(live):
    assert {kind for kind, _label in preprocessor_module.GUIDE_PREPROCESSORS} <= set(live["handled"])
