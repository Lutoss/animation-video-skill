"""Track with keys in the wrong time order (2026-12-13): the engine sorted the keys silently, in the trial run the
water then simply did not rise. Now the build aborts and names scene, track and the two keys. The same target time
computed two ways (floating point, Codex review 14) is however equal and a jump.

  python -X utf8 -m unittest discover -s kit\\tests -p "test_picture_*.py" -v
"""
import unittest

from test_picture_helper import check, variant

ANCHOR = "api.move(group, { rotate: [['start', 0], ['end', 24, 'linear']] });"

# Looks for an offset k at which 'start+k' and the rounded absolute time differ only in floating point, puts the
# larger value first (the case that aborted before) and checks the output values before and after the jump.
# Every deviation throws in the build and turns the test red.
JUMP = ANCHOR + r"""
  {
    const B = '#shapes.visible', B0 = api.time(B);   // later scene: start time not 0
    let A = null, R = null;
    for (let i = 1; i < 100 && A === null; i++) {
      const a = api.time(`${B}+${i / 100}`), r = Number(a.toFixed(6));
      if (a !== r) { A = a; R = r; }
    }
    if (A === null) throw new Error('TESTCASE: no offset with a floating point remainder found');
    const large = A > R ? `${B}+${(A - B0).toFixed(2)}` : { absolute: R };
    const small = A > R ? { absolute: R } : `${B}+${(A - B0).toFixed(2)}`;
    if (!(api.time(large) > api.time(small))) throw new Error('TESTCASE: order not established');
    const f = api.track([[large, 0], [small, 100]], 'linear', 'probe');
    const T = Math.max(A, R);
    const v = [f(T - 0.05), f(T + 0.05)];   // at the time itself the first value still applies (Engine.track: t <= first key)
    if (v.join(',') !== '0,100') throw new Error('TESTCASE: values at the jump ' + v.join(','));
    const g = api.track([['start+0.5', 0], ['start+0.5', 5]], 'linear', 'probe2');
    const w = [g(api.start + 0.4), g(api.start + 0.6)];
    if (w.join(',') !== '0,5') throw new Error('TESTCASE: values at the exactly equal jump ' + w.join(','));
  }
"""


class TrackOrder(unittest.TestCase):
    def test_swapped_keys_abort_the_build(self):
        v = variant("track order", replace={"scenes.js": [(ANCHOR, "api.move(group, { rotate: [['end', 0], ['start', 24, 'linear']] });")]})
        rc, _, out = check(v, "--page-only")
        self.assertNotEqual(rc, 0, out)
        self.assertIn('Track "move.rotate" in scene opening: key 2 at "start"', out)
        self.assertIn('is before key 1 at "end"', out)

    def test_equal_time_is_a_jump(self):
        """two keys at the same time, once exactly equal, once different only in floating point: no error,
        before the time the first value, from it the second"""
        v = variant("track order equal", replace={"scenes.js": [(ANCHOR, JUMP)]})
        rc, _, out = check(v, "--page-only")
        self.assertNotIn("time order", out)
        self.assertNotIn("TESTCASE", out)
        self.assertEqual(rc, 0, out)


if __name__ == "__main__":
    unittest.main()
