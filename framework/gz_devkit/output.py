"""Deliver Gazebo sensor readings to Python callbacks."""

from .output_hub import OutputHub
from .output_mode import resolve_output_mode


class Output:
    def __init__(self, sources):
        self._hub = OutputHub()
        self._sources = sources
        self.register = self._hub.register
        self.unregister = self._hub.unregister

    def step(self, stamp, *, physics_step=None):
        self._hub.emit(stamp, self._sources, physics_step=physics_step)


def setup_output(cameras=(), joint=None, imu=(), lidars=()):
    """Accept (name, kind, reader) sources returned by the driver."""
    resolve_output_mode()
    return Output([*cameras, *([joint] if joint else []), *imu, *lidars])
