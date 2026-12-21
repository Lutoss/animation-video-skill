"""Frame reuse under a slow camera move (2026-12-21): render.mjs reuses the last screenshot when renderFrame returns the
same signature. putCamera reported zoom and rotation with three decimals but applied them with five and four, so a slow
move (zoom 1 to 1.02 over a calm scene) changed the picture in every frame while the signature stood still for up to 30
frames: the MP4 held stale frames, and the seam check reported "MP4 deviates from the freshly rendered reference". The
signature is now the transform that is applied.

  python -X utf8 -m unittest discover -s kit\\tests -p "test_picture_*.py" -v
"""
import json
import re
import unittest

from test_picture_helper import FILM, py, scene, small

TEXT = ("const t = api.el('div', '', 'Slow camera over a calm scene with text'); "
        "t.style.cssText = 'position:absolute;left:60px;top:150px;font-size:30px'; root.appendChild(t); ")
# 8 s with a 3 s fade (frames 75 to 164): 74 still frames before it and 74 after it are reused, every frame of the fade is rendered
FADE_REUSED = (148, 240)
LONG = [{"id": "a", "text": "", "duration": 8, "allow_still": True, "scene": {"kind": "a"}}]


def render(p, *extra):
    r = py(FILM, "--project", p, "render", *extra)
    out = r.stdout + r.stderr
    m = re.search(r"(\d+) of (\d+) frames reused", out)
    return r.returncode, (int(m.group(1)), int(m.group(2))) if m else None, out


class CameraReuse(unittest.TestCase):
    def test_slow_zoom_renders_every_frame(self):
        p = small("camera slow zoom", scene(TEXT + "api.camera({ zoom: [['start', 1], ['end', 1.02, 'linear']] });"), segments=LONG)
        rc, reused, out = render(p, "--parts", "2")
        self.assertEqual(reused, (0, 240), out)      # the scale changes in every frame, so no frame may be reused
        seams = json.loads((p / "out" / "_build" / "final_check.json").read_text(encoding="utf-8"))["measured"]["seams"]
        self.assertEqual([s["ok"] for s in seams], [True], out)
        self.assertEqual(rc, 0, out)

    def test_slow_rotation_renders_every_frame(self):
        p = small("camera slow rotation", scene(TEXT + "api.camera({ rotate: [['start', 0], ['end', 0.2, 'linear']] });"), segments=LONG)
        rc, reused, out = render(p, "--parts", "1")
        self.assertEqual(reused, (0, 240), out)
        self.assertEqual(rc, 0, out)

    def test_still_scene_is_still_reused(self):
        p = small("camera none", scene(TEXT), segments=LONG)
        rc, reused, out = render(p, "--parts", "1")
        self.assertEqual(reused, (239, 240), out)    # the fix must not switch the reuse off
        self.assertEqual(rc, 0, out)

    def test_slow_fade_between_scenes_renders_every_frame_of_the_fade(self):
        # same error in putSection: opacity had three decimals in the signature and four in the style, so the first and
        # last frames of a 3 s fade were reused although the opacity changed
        seg = [{"id": "a", "text": "", "duration": 4, "allow_still": True, "scene": {"kind": "a"}},
               {"id": "b", "text": "", "duration": 4, "allow_still": True, "scene": {"kind": "a", "transition": {"kind": "fade", "duration": 3}}}]
        p = small("camera slow fade", scene(TEXT), segments=seg)
        rc, reused, out = render(p, "--parts", "1")
        self.assertEqual(reused, FADE_REUSED, out)
        self.assertEqual(rc, 0, out)


if __name__ == "__main__":
    unittest.main()
