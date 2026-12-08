"""Validate a live Python camera callback in the Gazebo image."""

import sys
import time

from gz_devkit import GzDriver


class CameraOutputDriver(GzDriver):
    def setup(self, world):
        self.frame = None
        self.output = self.setup_output()
        self.output.register(self.receive, kinds=['rgb'])

    def receive(self, frame):
        max_step_size = float(self.world.findtext('physics/max_step_size', '0.001'))
        assert type(frame.physics_step) is int, frame.physics_step
        assert frame.physics_step == round(frame.stamp / max_step_size), frame.physics_step
        assert frame.stamp_estimated is False
        self.frame = frame

    def main(self):
        deadline = time.monotonic() + 45
        while self.frame is None and time.monotonic() < deadline and not self._should_quit:
            self.step_output(self.output)
            time.sleep(0.05)
        assert self.frame is not None, 'Camera output timed out'
        data = self.frame.data
        assert data.shape == (480, 640, 3), data.shape
        assert data.dtype.name == 'uint8', data.dtype
        assert data.min() != data.max(), 'The camera produced a constant image'
        assert 'rclpy' not in sys.modules
        print('Python RGB 640x480 uint8, nonconstant, without ROS', flush=True)
