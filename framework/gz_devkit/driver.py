"""Manage one paused Gazebo workload and its Python driver lifecycle."""

from contextlib import ExitStack
import importlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time
import traceback
from xml.etree import ElementTree as ET

from .output import setup_output
from .output_mode import resolve_output_mode
from .scene import build_world, load_scene, model_roots, sun
from .sensors import discover
from .transport import TopicReader, TopicSubscription, stamp_ns


def load_io_plugin(spec):
    if not spec:
        return None
    if not re.fullmatch(r'[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*:[A-Za-z_]\w*', spec):
        raise ValueError(f'GZ_IO_PLUGIN must be module:function, got {spec!r}')
    search = os.environ.get('GZ_IO_PLUGIN_PATH')
    if search:
        paths = search.split(os.pathsep)
        for path in paths:
            if not path or not Path(path).is_dir():
                raise ValueError(f'GZ_IO_PLUGIN_PATH entry is not a directory: {path!r}')
        sys.path[:0] = paths
    module, function = spec.split(':')
    try:
        plugin = getattr(importlib.import_module(module), function)
        if not callable(plugin):
            raise TypeError(f'{function} is not callable')
    except Exception as exc:
        raise ValueError(f'Cannot load GZ_IO_PLUGIN={spec!r}: {exc}') from exc
    return plugin


def stop_process(process):
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=8)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()


class _IOFiles:
    def __init__(self, directory, run_id, stack):
        self.directory = directory
        self.run_id = run_id
        self.stack = stack
        self.ready = directory / 'ready'
        self.ready.unlink(missing_ok=True)
        self.published = False

    def _write(self, target, text):
        if self.published:
            raise RuntimeError('GZ_IO_DIR already marked ready')
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=self.directory,
                                         delete=False) as stream:
            temporary = Path(stream.name)
            try:
                stream.write(text)
                stream.close()
                temporary.replace(target)
            finally:
                temporary.unlink(missing_ok=True)

    def write_io_file(self, name, text):
        if not name or name in ('.', '..', 'ready') or Path(name).name != name:
            raise ValueError(f'Invalid I/O filename: {name!r}')
        target = self.directory / name
        self._write(target, text)
        self.stack.callback(target.unlink, missing_ok=True)

    def mark_ready(self):
        self._write(self.ready, json.dumps({'api_version': 1, 'run_id': self.run_id}))
        self.published = True


class GzDriver:
    WORLD = None
    stage = 'headless'

    def __init__(self, world=None):
        if world is not None:
            self.WORLD = world
        self._should_quit = False

    def _on_signal(self, signum, frame):
        self._should_quit = True

    def _prepare(self, stack):
        path = Path(self.WORLD).resolve()
        roots = (*model_roots(), path.parent, path.parent.parent / 'models', Path.cwd() / 'models')
        self.env = dict(os.environ)
        self.env['GZ_SIM_RESOURCE_PATH'] = ':'.join(map(str, roots))
        directory = Path(stack.enter_context(tempfile.TemporaryDirectory(
            prefix='gz-scene-', dir=os.environ.get('XDG_RUNTIME_DIR') or None)))
        self.directory = directory
        scene = None
        if path.suffix.lower() in ('.yaml', '.yml'):
            scene = load_scene(path)
            sdf = build_world(scene, roots, staging_dir=directory)
            path = directory / 'scene.sdf'
            ET.ElementTree(sdf).write(path, encoding='utf-8')
        else:
            sdf = ET.parse(path).getroot()
        self.world_path = path
        self.world = sdf.find('world')
        if self.world is None:
            raise ValueError(f'{path} must contain an SDF world')
        self._step_ns = int(float(self.world.findtext('physics/max_step_size', '0.001'))
                            * 1_000_000_000)
        if self._step_ns <= 0:
            raise ValueError('Gazebo max_step_size must be at least one nanosecond')
        self._stats = TopicSubscription(f"/world/{self.world.attrib['name']}/stats",
                                        self.env, stack)
        self.sensors = discover(self.world, roots)
        self.model_name = next((sensor.name for sensor in self.sensors
                                if sensor.kind == 'joint_state'), None)
        if self.model_name is None:
            self.model_name = self.world.findtext('include/name')
        inline = self.world.find('model')
        if self.model_name is None and inline is not None:
            self.model_name = inline.get('name')
        self.add_light = scene is None and self.world.find('light') is None

    def _service(self, service, request_type, response_type, request):
        name = self.world.attrib['name']
        run = subprocess.run(
            ['gz', 'service', '-s', f'/world/{name}/{service}', '--reqtype',
             f'gz.msgs.{request_type}', '--reptype', f'gz.msgs.{response_type}',
             '--timeout', '2000', '--req', request],
            env=self.env, capture_output=True, text=True, timeout=8,
        )
        if run.returncode or 'timed out' in run.stdout.lower():
            raise RuntimeError(f'Gazebo {service}: {run.stdout.strip()} {run.stderr.strip()}')
        return run.stdout

    def _start(self, stack):
        ready = self.directory / 'launcher-ready'
        env = dict(self.env, GZ_WORLD=str(self.world_path), GZ_RUN='0',
                   GZ_UP_READY_FILE=str(ready))
        # Use the checkout launcher for scene runs so launcher and driver revisions match.
        launcher = Path(__file__).resolve().parents[2] / 'script/gz-up.sh'
        command = ['bash', str(launcher)] if launcher.is_file() else ['gz-up']
        if any(sensor.kind in ('rgb', 'depth', 'lidar_3d') for sensor in self.sensors):
            extra = env.get('GZ_SIM_EXTRA_ARGS', '')
            env['GZ_SIM_EXTRA_ARGS'] = f'--headless-rendering {extra}'
        self.process = subprocess.Popen([*command, self.stage], env=env, start_new_session=True)
        stack.callback(stop_process, self.process)
        world = self.world.attrib['name']
        deadline = time.monotonic() + int(self.env.get('GZ_WS_WAIT_TIMEOUT', '120'))
        while not self._should_quit and time.monotonic() < deadline:
            if self.process.poll() is not None:
                raise RuntimeError(f'gz-up exited with status {self.process.returncode}')
            services = subprocess.check_output(['gz', 'service', '-l'], env=self.env,
                                               text=True, timeout=8)
            if ready.is_file() and f'/world/{world}/scene/info' in services.splitlines():
                return world
        if not self._should_quit:
            raise TimeoutError(f'Gazebo world {world!r} did not become ready')
        return world

    def _configure(self, world, plugin, stack):
        if self.add_light:
            light = ET.tostring(sun(), encoding='unicode')
            response = self._service('create', 'EntityFactory', 'Boolean',
                                     f'sdf: {json.dumps(f"<sdf version=\"1.9\">{light}</sdf>")}')
            if 'data: true' not in response:
                raise RuntimeError('Gazebo rejected the default light')
        if plugin is not None:
            io_dir = Path(self.env.get('GZ_IO_DIR') or self.directory / 'io')
            io_dir.mkdir(parents=True, exist_ok=True)
            files = _IOFiles(io_dir, self.directory.name, stack)
            config = {'write_io_file': files.write_io_file, 'mark_ready': files.mark_ready,
                      'api_version': 1, 'io_dir': io_dir,
                      'world_path': self.world_path, 'directory': self.directory,
                      'sensors': self.sensors, 'env': self.env}
            try:
                cleanup = plugin(world, self.model_name, config)
                if cleanup is not None:
                    if not callable(cleanup):
                        raise TypeError('GZ_IO_PLUGIN must return None or a callable cleanup')
                    stack.callback(cleanup)
            finally:
                stack.callback(files.ready.unlink, missing_ok=True)
        if self.env.get('GZ_RUN', '1') == '1':
            if 'data: true' not in self._service('control', 'WorldControl', 'Boolean', 'pause: false'):
                raise RuntimeError('Gazebo rejected the unpause request')

    def run(self):
        """Run the driver and return a process exit code."""
        if (os.environ.get('GZ_BRIDGE_CONFIG') or
                os.environ.get('GZ_IO_PLUGIN') == 'gz_devkit.ros_bridge:setup'):
            print('GZ_BRIDGE_CONFIG and the bundled GZ_IO_PLUGIN are retired. '
                  'Use gazebo_ros_io with its sidecar.', file=sys.stderr)
            return 2
        try:
            resolve_output_mode()
            plugin = load_io_plugin(os.environ.get('GZ_IO_PLUGIN'))
            with ExitStack() as stack:
                for sig in (signal.SIGINT, signal.SIGTERM):
                    stack.callback(signal.signal, sig, signal.signal(sig, self._on_signal))
                self._prepare(stack)
                self._stack = stack
                world = self._start(stack)
                if not self._should_quit:
                    self._configure(world, plugin, stack)
                    try:
                        self.setup(world)
                        self.main()
                    finally:
                        self.shutdown()
        except Exception:
            traceback.print_exc()
            return 1
        return 0

    def setup_output(self):
        readable = ('rgb', 'depth', 'imu', 'lidar_2d', 'lidar_3d', 'joint_state')
        sources = [(sensor.name, sensor.kind,
                    TopicReader(sensor, self.env, self._stack, self._step_ns).read)
                   for sensor in self.sensors if sensor.kind in readable]
        return setup_output(cameras=sources)

    def step_output(self, output):
        """Dispatch output using the latest world statistics for untimed readings."""
        stats = self._stats.read()
        if stats is not None:
            stamp = stamp_ns(stats.get("simTime", {})) / 1_000_000_000
            output.step(stamp, physics_step=int(stats.get("iterations", 0)))

    def setup(self, world):
        """Configure the driver after the world becomes available."""

    def main(self):
        """Keep the workload alive until signaled."""
        while not self._should_quit:
            status = self.process.poll()
            if status is not None:
                if status:
                    raise RuntimeError(f'gz-up exited with status {status}')
                return
            time.sleep(0.05)

    def shutdown(self):
        """Release any resources owned by the subclass."""


class DefaultWorldDriver(GzDriver):
    """Play an SDF world or assembled YAML scene until signaled."""
