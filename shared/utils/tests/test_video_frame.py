# Copyright (c) 2026 DeepBeepMeep - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
from __future__ import annotations

import unittest

import numpy as np
import torch
from PIL import Image

from shared.utils.utils import get_video_frame


class VideoFrameFromImageTest(unittest.TestCase):
    def setUp(self):
        self.image = Image.fromarray(np.full((8, 6, 3), 200, dtype=np.uint8), mode="RGB")

    def test_a_pil_guide_is_its_own_frame(self):
        # This used to raise TypeError: unhashable type: 'Image' from the ffprobe probe.
        self.assertIs(get_video_frame(self.image, 0, return_PIL=True), self.image)

    def test_tensor_output_is_normalised(self):
        frame = get_video_frame(self.image, 3, return_PIL=False)
        self.assertIsInstance(frame, torch.Tensor)
        self.assertEqual(tuple(frame.shape), (3, 8, 6))
        self.assertGreaterEqual(float(frame.min()), -1.0)
        self.assertLessEqual(float(frame.max()), 1.0)
        # 200/255 -> about 0.568 in [-1, 1]
        self.assertAlmostEqual(float(frame.mean()), 200 / 127.5 - 1.0, places=3)


if __name__ == "__main__":
    unittest.main()
