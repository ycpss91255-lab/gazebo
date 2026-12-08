"""Check the native SceneBroadcaster response for two instances of one asset."""

from pathlib import Path
import re

from gz_devkit import GzDriver


class VisibilityDriver(GzDriver):
    WORLD = str(Path(__file__).with_name('visibility_scene.yaml'))

    def main(self):
        response = self._service('scene/info', 'Empty', 'Scene', '')
        assert re.search(r'name: "hidden"', response), response
        assert re.search(r'name: "shown"', response), response
        assert len(re.findall(r'name: "orange"', response)) == 1, response
        print('Gazebo included both models and only the visible instance has a visual')
