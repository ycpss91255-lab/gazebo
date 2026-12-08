from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "framework"))

from gz_devkit.output import setup_output
from gz_devkit.transport import decode_reading


class FrameTimingTest(unittest.TestCase):
    def test_native_timestamp_takes_precedence_over_readout_clock(self):
        message = {"header": {"stamp": {"sec": "3", "nsec": 250000000}}}
        output = setup_output(joint=("joints", "joint_state",
                                     lambda: decode_reading("joint_state", message)))
        frames = []
        output.register(frames.append)
        output.step(10.0, physics_step=150)
        frame, = frames
        self.assertEqual(frame.stamp, 3.25)
        self.assertIsNone(frame.physics_step)
        self.assertFalse(frame.stamp_estimated)
        self.assertEqual(frame.data["names"], [])

    def test_untimed_reading_marks_the_caller_clock_as_estimated(self):
        data = dict(names=[], positions=[], velocities=[], efforts=[])
        output = setup_output(joint=("joints", "joint_state", lambda: data))
        frames = []
        output.register(frames.append)
        output.step(10.0, physics_step=150)
        output.step(11.0)
        self.assertEqual([(f.stamp, f.physics_step, f.stamp_estimated) for f in frames],
                         [(10.0, 150, True), (11.0, None, True)])
