# Copyright (c) 2026 DeepBeepMeep - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
from __future__ import annotations

import unittest

from shared.gradio.form_sync import normalise_field_values
from shared.utils.setting_values import choice_flag, choice_value

KERNEL_CHOICES = [("Preserve Precision", "strict"), ("Allow Faster Approximate Kernels", "fast")]
INT8_CHOICES = [("Disabled: PyTorch (slowest, most precise)", "disabled"), ("Auto (best available)", "auto")]


class FakeComponent:
    def __init__(self, choices=None):
        self.choices = choices


class ChoiceFlagTest(unittest.TestCase):
    def test_labels_and_numbers(self):
        self.assertEqual(choice_flag("Keep Backgrounds behind all Reference Images"), 0)
        self.assertEqual(choice_flag("Remove Background behind People / Objects"), 1)
        self.assertEqual(choice_flag(1), 1)
        self.assertEqual(choice_flag(0), 0)
        self.assertEqual(choice_flag("1"), 1)
        self.assertEqual(choice_flag("0"), 0)
        self.assertEqual(choice_flag(""), 0)
        self.assertEqual(choice_flag(None), 0)
        self.assertEqual(choice_flag(True), 1)
        self.assertEqual(choice_flag(False), 0)


class ChoiceValueTest(unittest.TestCase):
    def test_labels_resolve_to_values(self):
        for label, value in KERNEL_CHOICES + INT8_CHOICES:
            self.assertEqual(choice_value(KERNEL_CHOICES + INT8_CHOICES, label), value)

    def test_values_and_unknown_text_stay_unchanged(self):
        self.assertEqual(choice_value(KERNEL_CHOICES, "fast"), "fast")
        self.assertEqual(choice_value(KERNEL_CHOICES, "unknown text"), "unknown text")
        self.assertEqual(choice_value(None, "fast"), "fast")


class NormaliseFieldValuesTest(unittest.TestCase):
    def test_indices_point_into_a_longer_input_list(self):
        components = [FakeComponent(KERNEL_CHOICES), FakeComponent(INT8_CHOICES)]
        values = ["first", "second", "Allow Faster Approximate Kernels", "tail", "Auto (best available)"]
        result = normalise_field_values(components, [2, 4], values)
        self.assertEqual(result, ["first", "second", "fast", "tail", "auto"])
        self.assertEqual(len(result), len(values))
        self.assertEqual(values[2], "Allow Faster Approximate Kernels")

    def test_components_without_choices_are_untouched(self):
        self.assertEqual(normalise_field_values([FakeComponent(), FakeComponent(KERNEL_CHOICES)], [0, 1], ["3.5", "fast"]), ["3.5", "fast"])

    def test_index_beyond_the_values_is_skipped(self):
        self.assertEqual(normalise_field_values([FakeComponent(KERNEL_CHOICES)], [9], ["a"]), ["a"])


if __name__ == "__main__":
    unittest.main()
