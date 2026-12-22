import json
import os
from pathlib import Path

from gz_devkit import GzDriver


def attach(world, model, config):
    assert config['api_version'] == 1
    assert not (config['io_dir'] / 'ready').exists()
    assert any(sensor.topic == '/clock' for sensor in config['sensors'])
    config['write_io_file']('bridge.yaml', '[]')
    config['write_io_file']('joint_map.json', '{}')
    config['mark_ready']()


class CheckPublication(GzDriver):
    def main(self):
        directory = Path(os.environ['GZ_IO_DIR'])
        assert json.loads((directory / 'ready').read_text()) == {
            'api_version': 1, 'run_id': self.directory.name,
        }
        assert (directory / 'bridge.yaml').read_text() == '[]'
        assert (directory / 'joint_map.json').read_text() == '{}'
        print('Mounted I/O plugin published a complete set')
