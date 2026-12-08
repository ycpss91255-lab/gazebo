import os
from pathlib import Path
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'framework'))


def test_engine_free_import():
    subprocess.run([sys.executable, '-c',
                    "import gz_devkit, sys; assert not {'gz', 'rclpy'} & sys.modules.keys()"],
                   env=dict(os.environ, PYTHONPATH='framework'), check=True)


def test_load_single_driver_and_prefer_world(tmp_path):
    from gz_devkit.run_scene import build_driver

    path = tmp_path / 'driver.py'
    path.write_text('from gz_devkit import GzDriver\nclass Custom(GzDriver): WORLD = "own.sdf"\n')
    assert build_driver('cli.sdf', path).WORLD == 'own.sdf'
    path.write_text(path.read_text() + 'class Other(GzDriver): pass\n')
    with pytest.raises(ValueError, match='exactly one'):
        build_driver('cli.sdf', path)


def test_lifecycle_exception_and_signal(tmp_path, capsys):
    from gz_devkit import GzDriver

    class Driver(GzDriver):
        def _start(self, stack):
            return 'test'

        def _configure(self, world, plugin, stack):
            pass

        def setup(self, world):
            assert world == 'test'
            raise RuntimeError('setup failed')

        def shutdown(self):
            self.stopped = True

    path = tmp_path / 'world.sdf'
    path.write_text('<sdf version="1.9"><world name="test"/></sdf>')
    driver = Driver(path)
    assert driver.run() == 1
    assert driver.stopped
    assert 'Traceback' in capsys.readouterr().err
    driver._on_signal(2, None)
    assert driver._should_quit


def test_scene_expands_and_resolves(tmp_path):
    from gz_devkit.scene import build_world, rpy_to_quat, to_spawn_specs

    model = tmp_path / 'crate'
    model.mkdir()
    (model / 'model.sdf').write_text('<sdf><model name="crate"/></sdf>')
    scene = {'objects': [{'model': 'package://crate/model.sdf', 'count': 2,
                          'spacing': [2, 0, 0], 'mobility': 'static',
                          'pose': {'xyz': [1, 2, 3], 'rpy': [0, 0, 90]}}]}
    specs = to_spawn_specs(scene, [tmp_path])
    assert [(s.name, s.path, s.xyz) for s in specs] == [
        ('crate_0', model / 'model.sdf', (1, 2, 3)),
        ('crate_1', model / 'model.sdf', (3, 2, 3)),
    ]
    assert rpy_to_quat([0, 0, 90]) == pytest.approx((2**-.5, 0, 0, 2**-.5))
    world = build_world(scene, [tmp_path])
    assert world.findtext('world/include/uri') == 'model://crate/model.sdf'
    assert world.findtext('world/include/static') == 'true'
    assert float(world.findtext('world/include/pose').split()[-1]) == pytest.approx(1.5707963)
    with pytest.raises(ValueError, match='sensors'):
        to_spawn_specs({'robot': {'sensors': {}}}, [tmp_path])
    with pytest.raises(FileNotFoundError, match=str(tmp_path)):
        to_spawn_specs({'robot': {'model': 'missing.sdf'}}, [tmp_path])


def test_output_registration_and_plugin(monkeypatch):
    from gz_devkit.driver import load_io_plugin
    from gz_devkit.output import setup_output
    import numpy as np

    frames = []
    def read():
        return np.array([[[1, 2, 3, 255]]])

    out = setup_output(cameras=[('cam', 'rgb', read)])
    out.register(frames.append, ['rgb'])
    out.step(1.5, physics_step=1500)
    assert len(frames) == 1
    assert frames[0].stamp == 1.5
    assert frames[0].data.dtype == np.uint8
    assert frames[0].data.tolist() == [[[1, 2, 3]]]
    monkeypatch.setenv('GZ_OUTPUT_MODE', 'ros')
    with pytest.raises(ValueError, match='GZ_OUTPUT_MODE.*python'):
        setup_output()
    with pytest.raises(ValueError, match='GZ_IO_PLUGIN'):
        load_io_plugin('malformed')
