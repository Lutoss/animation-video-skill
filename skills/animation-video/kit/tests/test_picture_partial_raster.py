"""Determinism without grain (2026-12-13): if an element changes in every frame over an edge, Chromium rasterised only
the changed area anew, and the edge came out differently depending on the previous frame. render.mjs therefore starts
Chromium with --disable-partial-raster. The test takes the special solution (own layer for the breathing dot) away from
the template and still demands equal hashes; without the flag it was red (4 frames, up to 21 steps).

  python -X utf8 -m unittest discover -s kit\\tests -p "test_picture_*.py" -v
"""
import unittest

from test_picture_helper import check, variant


class PartialRaster(unittest.TestCase):
    def test_dot_without_own_layer_stays_deterministic(self):
        v = variant("partial raster", replace={"scenes.js": [(
            "{ class: 'full', width: W, height: H, style: 'will-change: transform' }", "{ class: 'full', width: W, height: H }")]})
        rc, rep, out = check(v)
        self.assertIn("Determinism: 16 frames, all hashes equal", out)
        self.assertEqual(rc, 0, out)


if __name__ == "__main__":
    unittest.main()
