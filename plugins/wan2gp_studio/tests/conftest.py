"""Shared pytest setup for the Studio test suite."""
import json
import os
import sys
from pathlib import Path

import pytest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
PLUGIN_DIR = os.path.dirname(TESTS_DIR)
PLUGINS_ROOT = os.path.dirname(PLUGIN_DIR)
REPO_ROOT = os.path.dirname(PLUGINS_ROOT)

for path in (REPO_ROOT, PLUGINS_ROOT):
    if path not in sys.path:
        sys.path.insert(0, path)

#: Sample WanGP processor catalog shared with the Vitest suite and the Playwright E2E: one contract for the SPA and the engine.
PROCESSOR_CATALOG_FIXTURE = Path(TESTS_DIR) / "fixtures" / "processors" / "catalog_sample.json"


@pytest.fixture
def processor_catalog():
    """The sample processor catalog, shaped as the live discovery shapes it."""
    from wan2gp_studio.graph.processors import ProcessorCatalog  # noqa: PLC0415 - after sys.path is ready

    return ProcessorCatalog.from_dict(json.loads(PROCESSOR_CATALOG_FIXTURE.read_text(encoding="utf-8")))


@pytest.fixture
def injected_processor_catalog(processor_catalog):
    """Serves the sample catalog wherever the graph engine asks for WanGP's processors."""
    from wan2gp_studio.graph import processors  # noqa: PLC0415 - after sys.path is ready

    processors.set_catalog_provider(lambda: processor_catalog)
    yield processor_catalog
    processors.set_catalog_provider(None)
