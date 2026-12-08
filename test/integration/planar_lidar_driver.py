"""Validate 3D output from a live one-row Harmonic GPU lidar."""

import time

import numpy as np

from gz_devkit import GzDriver


class PlanarLidarDriver(GzDriver):
    def setup(self, world):
        self.points = None
        self.output = self.setup_output()
        self.output.register(self.receive, kinds=['lidar_3d'])

    def receive(self, frame):
        self.points = frame.data

    def main(self):
        deadline = time.monotonic() + 30
        while self.points is None and time.monotonic() < deadline and not self._should_quit:
            self.output.step(time.monotonic())
            time.sleep(0.05)
        assert self.points is not None, 'Planar lidar output timed out'
        assert self.points.shape == (32, 3), self.points.shape
        assert np.isfinite(self.points).all()
        np.testing.assert_allclose(self.points[:, 0], 1.9, atol=0.02)
        np.testing.assert_array_equal(self.points[:, 2], 0)
        print('Native planar GPU lidar returned 32 finite XYZ points at z=0', flush=True)
