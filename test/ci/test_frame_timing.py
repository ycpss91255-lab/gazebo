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
        output.step(10.0)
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
        self.assertEqual([(f.stamp, f.physics_step, f.stamp_estimated) for f in frames],
                         [(10.0, 150, True)])

    def test_native_step_is_derived_from_the_sensor_stamp(self):
        message = {"header": {"stamp": {"sec": "3", "nsec": 250000000}}}
        output = setup_output(joint=("joints", "joint_state",
                                     lambda: decode_reading("joint_state", message, 2_500_000)))
        frames = []
        output.register(frames.append)
        output.step(10.0, physics_step=4000)
        self.assertEqual(frames[0].physics_step, 1300)
        self.assertFalse(frames[0].stamp_estimated)

    def test_untimed_reading_requires_stamp_and_step(self):
        data = dict(names=[], positions=[], velocities=[], efforts=[])
        output = setup_output(joint=("joints", "joint_state", lambda: data))
        output.register(lambda frame: None)
        with self.assertRaisesRegex(ValueError, "untimed reader.*physics_step"):
            output.step(11.0)
        with self.assertRaisesRegex(ValueError, "untimed reader.*physics_step"):
            output.step(None, physics_step=150)

    def test_driver_output_tick_passes_world_stats_stamp_and_iteration(self):
        from unittest.mock import Mock

        from gz_devkit.driver import GzDriver

        driver = GzDriver()
        driver._stats = Mock()
        driver._stats.read.side_effect = [
            None, {"simTime": {"sec": "1", "nsec": 2000000}, "iterations": "504"},
        ]
        output = Mock()
        driver.step_output(output)
        output.step.assert_not_called()
        driver.step_output(output)
        output.step.assert_called_once_with(1.002, physics_step=504)


def test_driver_setup_output_uses_sdf_physics_step(tmp_path, monkeypatch):
    from contextlib import ExitStack

    from gz_devkit.driver import GzDriver
    from gz_devkit.transport import TopicSubscription

    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    world = tmp_path / "timing.sdf"
    world.write_text("""
        <sdf version="1.9">
          <world name="timing">
            <physics name="explicit" type="ignored">
              <max_step_size>0.0025</max_step_size>
            </physics>
            <model name="instrument">
              <link name="body">
                <sensor name="imu" type="imu"><topic>/test/imu</topic></sensor>
              </link>
            </model>
          </world>
        </sdf>
        """)
    packets = {
        "/world/timing/stats": {"simTime": {"nsec": 50_000_000}, "iterations": "20"},
        "/test/imu": {
            "header": {"stamp": {"nsec": 32_500_000}},
            "linearAcceleration": {},
            "angularVelocity": {},
        },
    }
    monkeypatch.setattr(TopicSubscription, "read", lambda subscription: packets[subscription.topic])

    driver = GzDriver(world)
    frames = []
    with ExitStack() as stack:
        driver._stack = stack
        driver._prepare(stack)
        output = driver.setup_output()
        output.register(frames.append, kinds=["imu"])
        driver.step_output(output)

    frame, = frames
    assert frame.stamp == 0.0325
    assert type(frame.physics_step) is int
    assert frame.physics_step == 32_500_000 // 2_500_000
    assert frame.stamp_estimated is False


def test_native_stamp_must_align_with_configured_physics_step():
    import pytest

    for nanoseconds in (-2_500_000, 2_500_001):
        message = {"header": {"stamp": {"nsec": nanoseconds}}}
        with pytest.raises(ValueError, match="stamp.*max_step_size"):
            decode_reading("joint_state", message, 2_500_000)
