# Copyright (c) 2026 DeepBeepMeep - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Static check: every setting_values helper used by a module is imported by that module."""
from __future__ import annotations

import io
import re
import unittest

MODULES = (
    "wgp.py",
    "shared/gradio/form_sync.py",
    "preprocessing/processors.py",
    "plugins/configuration/plugin.py",
)
HELPERS = ("choice_flag", "choice_value")


class SettingValuesImportTest(unittest.TestCase):
    def test_used_helpers_are_imported(self):
        for path in MODULES:
            source = io.open(path, encoding="utf-8").read()
            imported = set()
            for match in re.finditer(r"^from shared\.utils\.setting_values import (.+)$", source, re.MULTILINE):
                imported.update(name.strip() for name in match[1].split(","))
            for helper in HELPERS:
                used = re.search(rf"(?<![\w.]){helper}\(", source) is not None
                if used:
                    self.assertIn(helper, imported, f"{path} uses {helper} without importing it")


if __name__ == "__main__":
    unittest.main()
