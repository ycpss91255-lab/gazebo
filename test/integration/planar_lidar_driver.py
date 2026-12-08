"""Validate 3D output from live one-row Harmonic GPU lidars."""

import time

import numpy as np

from gz_devkit import GzDriver


class PlanarLidarDriver(GzDriver):
    def setup(self, world):
        self.points = {}
        self.output = self.setup_output()
        self.output.register(self.receive, kinds=['lidar_3d'])

    def receive(self, frame):
        max_step_size = float(self.world.findtext('physics/max_step_size', '0.001'))
        assert type(frame.physics_step) is int, frame.physics_step
        assert frame.physics_step == round(frame.stamp / max_step_size), frame.physics_step
        assert frame.stamp_estimated is False
        self.points[frame.name] = frame.data

    def main(self):
        deadline = time.monotonic() + 30
        while len(self.points) < 2 and time.monotonic() < deadline and not self._should_quit:
            self.step_output(self.output)
            time.sleep(0.05)
        assert self.points.keys() == {'lidar', 'tilted_lidar'}, self.points.keys()
        for points in self.points.values():
            assert points.shape == (32, 3), points.shape
            assert np.isfinite(points).all()
            np.testing.assert_allclose(points[:, 0], 1.9, atol=0.02)
        np.testing.assert_array_equal(self.points['lidar'][:, 2], 0)
        tilted = self.points['tilted_lidar']
        np.testing.assert_allclose(tilted[:, 2], np.hypot(tilted[:, 0], tilted[:, 1])
                                   * np.tan(0.3), atol=0.01)
        print('Native planar and tilted GPU lidars each returned 32 XYZ points on the wall',
              flush=True)
