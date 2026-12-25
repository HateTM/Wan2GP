"""Shared pytest setup for the Studio test suite."""
import os
import sys

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
PLUGIN_DIR = os.path.dirname(TESTS_DIR)
PLUGINS_ROOT = os.path.dirname(PLUGIN_DIR)
REPO_ROOT = os.path.dirname(PLUGINS_ROOT)

for path in (REPO_ROOT, PLUGINS_ROOT):
    if path not in sys.path:
        sys.path.insert(0, path)
