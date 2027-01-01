import hashlib
import json
import os
import subprocess
import shutil
from pathlib import Path

import pytest


def run_with_stub_image(tmp_path, command, image_cmd):
    docker = tmp_path / 'docker'
    # Stop after the first container launch and capture its arguments.
    docker.write_text(
        '#!/usr/bin/env python3\n'
        'import json, os, sys\n'
        'if sys.argv[1:] == ["image", "inspect", "--format", "{{json .Config.Cmd}}", "stub-sim"]:\n'
        '    print(os.environ["IMAGE_CMD"])\n'
        'if sys.argv[1] == "run":\n'
        '    with open(os.environ["LAUNCH_ARGS"], "w") as output:\n'
        '        json.dump(sys.argv[2:], output)\n'
        '    sys.exit(97)\n'
    )
    docker.chmod(0o755)
    npm = tmp_path / 'npm'
    npm.write_text('#!/bin/sh\nexit 0\n')
    npm.chmod(0o755)
    output = tmp_path / 'launch.json'
    env = dict(
        os.environ, PATH=f'{tmp_path}:{os.environ["PATH"]}',
        LAUNCH_ARGS=str(output), IMAGE_CMD=image_cmd, GZ_SMOKE_IMAGE='stub-sim',
        GZ_DEMO_IMAGE='stub-sim', VIEWER_IMAGE='stub-viewer', GZ_HEADLESS_IMAGE='stub-sim',
    )
    run = subprocess.run(['bash', *command], env=env, capture_output=True, text=True)
    return run, output


def test_stream_smoke_rejects_autostart_before_launch(tmp_path):
    run, output = run_with_stub_image(tmp_path, ('script/ci/stream_smoke.sh',), '["gz-up","stream"]')
    assert run.returncode == 1, run.stdout + run.stderr
    assert '["gz-up","stream"]' in run.stderr
    assert not output.exists()


@pytest.mark.parametrize('command', [
    ('script/ci/stream_smoke.sh',),
    ('script/ci/record_pendulum.sh', '/unused-capture'),
    ('script/ci/headless_smoke.sh',),
])
def test_simulation_runs_are_isolated(tmp_path, command):
    run, output = run_with_stub_image(tmp_path, command, '["sleep","infinity"]')
    assert run.returncode == 97, run.stdout + run.stderr
    args = json.loads(output.read_text())
    assert 'owner=gazebo-ci' in args
    assert '--init' in args
    if command[0].endswith('headless_smoke.sh'):
        assert args[args.index('--network') + 1] == 'none'
    else:
        assert 'host' not in args
        ports = [args[i + 1] for i, arg in enumerate(args) if arg == '-p']
        assert ports and all(port.startswith('127.0.0.1:') for port in ports)
    name = args[args.index('--name') + 1]
    assert f'GZ_PARTITION={name}' in args
    assert 'GZ_IP=127.0.0.1' in args
    assert any(
        arg.startswith('ROS_DOMAIN_ID=') and 0 <= int(arg.split('=')[1]) < 102
        for arg in args
    )


def test_recorder_can_capture_the_stack_started_by_the_operator(tmp_path):
    docker = tmp_path / 'docker'
    docker.write_text(
        '#!/usr/bin/env python3\n'
        'import json, os, sys\n'
        'with open(os.environ["LAUNCH_ARGS"], "a") as output:\n'
        '    output.write(json.dumps(sys.argv[1:]) + "\\n")\n'
    )
    docker.chmod(0o755)
    output = tmp_path / 'launch.json'
    env = dict(
        os.environ, PATH=f'{tmp_path}:{os.environ["PATH"]}', LAUNCH_ARGS=str(output),
        GZ_DEMO_WS_PORT='18002', GZ_DEMO_SERVE_PORT='18173',
    )
    run = subprocess.run(
        ['bash', 'script/ci/record_pendulum.sh', str(tmp_path)],
        env=env, capture_output=True, text=True,
    )
    assert run.returncode == 0, run.stdout + run.stderr
    calls = [json.loads(line) for line in output.read_text().splitlines()]
    assert len(calls) == 1
    assert calls[0][0] == 'run'
    assert calls[0][-2:] == ['18173', '18002']


def test_gui_runtime_runs_in_its_own_gz_partition(tmp_path):
    docker = tmp_path / 'docker'
    docker.write_text(
        '#!/usr/bin/env python3\n'
        'import json, os, sys\n'
        'if sys.argv[1] == "run":\n'
        '    with open(os.environ["LAUNCH_ARGS"], "w") as output:\n'
        '        json.dump(sys.argv[2:], output)\n'
        '    sys.exit(97)\n'
    )
    docker.chmod(0o755)
    output = tmp_path / 'launch.json'
    env = dict(
        os.environ, PATH=f'{tmp_path}:{os.environ["PATH"]}', LAUNCH_ARGS=str(output),
        GUI_TEST_ARTIFACTS=str(tmp_path / 'artifacts'),
    )
    run = subprocess.run(['bash', 'script/ci/gui_runtime.sh'], env=env,
                         capture_output=True, text=True)
    assert run.returncode == 97, run.stdout + run.stderr
    args = json.loads(output.read_text())
    name = args[args.index('--name') + 1]
    assert f'GZ_PARTITION={name}' in args


@pytest.fixture
def checkout_pair(tmp_path):
    candidates = {}
    for index in range(102):
        root = tmp_path / str(index) / 'gazebo'
        preferred = int(hashlib.sha256(os.fsencode(root)).hexdigest()[:8], 16) % 101
        if preferred in candidates:
            roots = [candidates[preferred], root]
            break
        candidates[preferred] = root
    for root in roots:
        root.mkdir(parents=True)
    return roots


@pytest.fixture(autouse=True)
def domain_reservations(tmp_path, monkeypatch):
    runtime = tmp_path / 'runtime'
    persistent = tmp_path / 'persistent'
    for directory in (runtime, persistent):
        directory.mkdir()
    monkeypatch.setenv('GZ_ROS_DOMAIN_RUNTIME_DIR', str(runtime))
    monkeypatch.setenv('GZ_ROS_DOMAIN_STATE_DIR', str(persistent))
    return runtime, persistent


def isolate(root):
    subprocess.run(['bash', 'script/checkout_identity.sh', 'isolate', str(root)],
                   check=True, timeout=30)
    overlay = root / '.env.local'
    assert overlay.is_file(), 'isolate must create the network environment overlay'
    return overlay.read_text()


def test_checkout_network_defaults_preserve_base_scaffold(checkout_pair, tmp_path):
    root, _ = checkout_pair
    scaffold = tmp_path / 'scaffold'
    subprocess.run(
        ['bash', '-c', 'source .base/dist/script/docker/lib/env_emit.sh; _scaffold_env_local "$1"',
         'bash', str(scaffold)], check=True, timeout=30,
    )
    assert isolate(root).startswith(scaffold.read_text())


def test_checkout_network_defaults_are_distinct_and_idempotent(checkout_pair):
    first, second = checkout_pair
    first_env = isolate(first)
    second_env = isolate(second)
    assert isolate(first) == first_env
    configs = [dict(line.split('=', 1) for line in env.splitlines() if line and not line.startswith('#')) for env in (first_env, second_env)]
    assert len({config['GZ_PARTITION'] for config in configs}) == 2
    assert len({config['ROS_DOMAIN_ID'] for config in configs}) == 2
    assert all(1 <= int(config['ROS_DOMAIN_ID']) <= 101 for config in configs)
    assert all(config['ROS_AUTOMATIC_DISCOVERY_RANGE'] == 'LOCALHOST' for config in configs)
    assert all(config.get('GZ_IP') == '127.0.0.1' for config in configs)


def test_same_checkout_path_has_distinct_partitions_for_different_machine_ids(tmp_path, monkeypatch):
    root = tmp_path / 'gazebo'
    root.mkdir()
    machine_id = tmp_path / 'machine-id'
    monkeypatch.setenv('GZ_MACHINE_ID_FILE', str(machine_id))
    partitions = []
    for identity in ('1' * 32, '2' * 32):
        machine_id.write_text(identity + '\n')
        (root / '.env.local').write_text('ROS_DOMAIN_ID=42\n')
        config = dict(line.split('=', 1) for line in isolate(root).splitlines() if line)
        partitions.append(config['GZ_PARTITION'])

    assert partitions[0] != partitions[1]


def test_checkout_network_defaults_keep_operator_values(checkout_pair):
    root, _ = checkout_pair
    (root / 'setup.local.toml').write_text('[[image.rules]]\nrule = "string:custom"\n')
    operator = '\ufeffexport ROS_DOMAIN_ID = "42"\nROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET'
    (root / '.env.local').write_text(operator)
    configured = isolate(root)
    assert configured.startswith(operator + '\n')
    assert configured.count('ROS_DOMAIN_ID') == 1
    assert configured.count('ROS_AUTOMATIC_DISCOVERY_RANGE') == 1
    assert 'GZ_PARTITION=gazebo-' in configured

    complete = operator + '\nGZ_PARTITION=chosen\nGZ_IP=192.0.2.1'
    (root / '.env.local').write_text(complete)
    assert isolate(root) == complete


def preferred_reservation(directory, root):
    preferred = int(hashlib.sha256(os.fsencode(root)).hexdigest()[:8], 16) % 101 + 1
    if preferred == 73:
        preferred = 74
    return directory / f'gazebo-ros-domain-{preferred}'


def reserve_domain(root, preferred):
    return subprocess.run(
        ['bash', '-c', 'source script/checkout_identity.sh; _reserve_ros_domain "$1" "$2" 101',
         'bash', str(root), str(preferred)], capture_output=True, text=True, timeout=10,
    )


def test_domain_all_preferred_slots(tmp_path):
    for preferred in range(1, 102):
        result = reserve_domain(tmp_path, preferred)
        assert result.returncode == 0, result.stderr
        assert int(result.stdout) == (74 if preferred == 73 else preferred)


@pytest.mark.parametrize('last_free', [None, 101])
def test_domain_full_probe(tmp_path, domain_reservations, last_free):
    runtime, persistent = domain_reservations
    for domain in range(1, 102):
        if domain not in (73, last_free):
            (runtime / f'gazebo-ros-domain-{domain}').symlink_to(persistent)
    result = reserve_domain(tmp_path, 1)
    if last_free is None:
        assert result.returncode != 0
        assert not result.stdout
        assert 'unable to reserve a ROS domain' in result.stderr
    else:
        assert result.returncode == 0, result.stderr
        assert int(result.stdout) == last_free


@pytest.mark.parametrize('foreign_runtime', [False, True])
def test_domain_migrates_legacy_73(checkout_pair, domain_reservations, foreign_runtime):
    root, other = checkout_pair
    runtime, persistent = domain_reservations
    for directory in domain_reservations:
        target = other if foreign_runtime and directory == runtime else root
        (directory / 'gazebo-ros-domain-73').symlink_to(target)
    (root / '.env.local').write_text('GZ_CHECKOUT_ROS_DOMAIN_ID=73\nROS_DOMAIN_ID=73\n')
    overlay = isolate(root)
    domain, = (line.split('=')[1] for line in overlay.splitlines() if line.startswith('ROS_DOMAIN_ID='))
    assert 1 <= int(domain) <= 101 and domain != '73'
    assert overlay.splitlines()[:2] == [f'GZ_CHECKOUT_ROS_DOMAIN_ID={domain}', f'ROS_DOMAIN_ID={domain}']
    for directory in domain_reservations:
        assert (directory / f'gazebo-ros-domain-{domain}').readlink() == root
        old = directory / 'gazebo-ros-domain-73'
        if foreign_runtime and directory == runtime:
            assert old.readlink() == other
        else:
            assert not old.is_symlink()
    assert isolate(root) == overlay


def test_domain_keeps_explicit_73(checkout_pair, domain_reservations):
    root, _ = checkout_pair
    (root / '.env.local').write_text('ROS_DOMAIN_ID=73\n')
    assert [line for line in isolate(root).splitlines() if 'ROS_DOMAIN_ID' in line] == ['ROS_DOMAIN_ID=73']
    assert all(not list(directory.iterdir()) for directory in domain_reservations)


@pytest.mark.parametrize('checkout, ci', [(None, None), ('73', None), ('42', '73')])
def test_domain_headless_default_and_overrides(tmp_path, monkeypatch, checkout, ci):
    monkeypatch.setenv('GZ_CHECKOUT_ROS_DOMAIN_ID', checkout or '')
    monkeypatch.setenv('GZ_CI_ROS_DOMAIN_ID', ci or '')
    command = ('-c', 'RANDOM=123; source script/ci/headless_smoke.sh')
    run, output = run_with_stub_image(tmp_path, command, '["sleep","infinity"]')
    assert run.returncode == 97, run.stdout + run.stderr
    domain, = (arg.split('=')[1] for arg in json.loads(output.read_text()) if arg.startswith('ROS_DOMAIN_ID='))
    if ci or checkout:
        assert domain == (ci or checkout)
    else:
        assert 0 <= int(domain) <= 101 and domain != '73'


def test_dangling_domain_reservations_are_reclaimed(checkout_pair, domain_reservations):
    root, deleted = checkout_pair
    deleted.rmdir()
    for directory in domain_reservations:
        preferred_reservation(directory, root).symlink_to(deleted)
    isolate(root)
    for directory in domain_reservations:
        assert preferred_reservation(directory, root).readlink() == root


def test_live_legacy_domain_reservation_is_kept(checkout_pair, domain_reservations):
    root, live = checkout_pair
    runtime, _ = domain_reservations
    occupied = preferred_reservation(runtime, root)
    occupied.symlink_to(live)
    assert f'ROS_DOMAIN_ID={occupied.name.rsplit("-", 1)[1]}' not in isolate(root).splitlines()
    assert occupied.readlink() == live


def test_legacy_saved_domain_is_persisted(checkout_pair, domain_reservations):
    root, _ = checkout_pair
    runtime, persistent = domain_reservations
    occupied = preferred_reservation(runtime, root)
    domain = occupied.name.rsplit('-', 1)[1]
    occupied.symlink_to(root)
    (root / '.env.local').write_text(f'GZ_CHECKOUT_ROS_DOMAIN_ID={domain}\nROS_DOMAIN_ID={domain}\n')
    assert f'ROS_DOMAIN_ID={domain}' in isolate(root).splitlines()
    assert preferred_reservation(persistent, root).readlink() == root


def test_saved_domain_survives_runtime_directory_reset(checkout_pair, domain_reservations):
    first, second = checkout_pair
    runtime, _ = domain_reservations
    saved = isolate(first)
    saved_domain = next(line for line in saved.splitlines() if line.startswith('ROS_DOMAIN_ID='))
    for link in runtime.iterdir():
        link.unlink()
    assert saved_domain not in isolate(second).splitlines()
    assert isolate(first) == saved
    assert preferred_reservation(runtime, first).readlink() == first


def test_concurrent_isolations_reserve_distinct_domains(checkout_pair, domain_reservations):
    processes = [
        subprocess.Popen(['bash', 'script/checkout_identity.sh', 'isolate', str(root)])
        for root in checkout_pair
    ]
    try:
        assert [process.wait(timeout=30) for process in processes] == [0, 0]
    finally:
        for process in processes:
            if process.poll() is None:
                process.kill()
                process.wait()
    domains = []
    for root in checkout_pair:
        overlay = (root / '.env.local').read_text()
        domain, = (line.split('=', 1)[1] for line in overlay.splitlines()
                   if line.startswith('ROS_DOMAIN_ID='))
        domains.append(domain)
        for directory in domain_reservations:
            assert (directory / f'gazebo-ros-domain-{domain}').readlink() == root
    assert domains[0] != domains[1]


def test_gz_up_rejects_missing_network_identity(tmp_path):
    env = {key: value for key, value in os.environ.items()
           if key not in {'ROS_DOMAIN_ID', 'ROS_AUTOMATIC_DISCOVERY_RANGE', 'GZ_PARTITION'}}
    gz = tmp_path / 'gz'
    gz.write_text('#!/bin/sh\nexit 97\n')
    gz.chmod(0o755)
    env['PATH'] = f'{tmp_path}:{os.environ["PATH"]}'
    run = subprocess.run(['bash', 'script/gz-up.sh', 'headless'], env=env,
                         capture_output=True, text=True, timeout=30)
    assert run.returncode != 0
    assert 'ROS_DOMAIN_ID' in run.stderr


@pytest.mark.parametrize('script', ['network_isolation.sh', 'ros_isolation.sh', 'scene_recipe_smoke.sh'])
def test_integration_cleanup_releases_only_its_reservations(tmp_path, domain_reservations, script):
    scratch = tmp_path / 'scratch'
    owned = scratch / 'checkout'
    owned.mkdir(parents=True)
    live = tmp_path / 'live'
    live.mkdir()
    for directory in domain_reservations:
        (directory / 'gazebo-ros-domain-101').symlink_to(owned)
        (directory / 'gazebo-ros-domain-100').symlink_to(live)

    for command, body in [
        ('mktemp', 'printf "%s\\n" "$TEST_SCRATCH"'),
        ('git', 'exit 97'),
        ('docker', 'exit 97'),
    ]:
        stub = tmp_path / command
        stub.write_text(f'#!/bin/sh\n{body}\n')
        stub.chmod(0o755)

    env = dict(os.environ, PATH=f'{tmp_path}:{os.environ["PATH"]}',
               TEST_SCRATCH=str(scratch), GZ_HEADLESS_IMAGE='stub-sim')
    run = subprocess.run(['bash', f'script/ci/{script}'], env=env,
                         capture_output=True, text=True, timeout=30)
    assert run.returncode == 97, run.stdout + run.stderr
    assert not scratch.exists()
    for directory in domain_reservations:
        assert sorted(directory.iterdir()) == [directory / 'gazebo-ros-domain-100']
        assert (directory / 'gazebo-ros-domain-100').readlink() == live

def test_cross_host_lab_defaults(tmp_path):
    ssh = tmp_path / 'ssh'
    ssh.write_text('#!/bin/sh\necho "$@" >&2\nexit 97\n')
    ssh.chmod(0o755)
    env = dict(os.environ, GZ_ISOLATION_SSH=str(ssh), GZ_CI_OWNER='', GZ_HEADLESS_IMAGE='')
    run = subprocess.run(
        ['script/ci/cross_host_isolation.sh', 'host-a', 'host-b'],
        env=env, capture_output=True, text=True, timeout=30,
    )
    assert run.returncode == 97
    assert "cd -- 'gazebo_ws_jobs/gazebo-cross-host'" in run.stderr
    assert "GZ_CI_OWNER='gazebo-cross-host'" in run.stderr
    assert "GZ_HEADLESS_IMAGE='gzws/gazebo-cross-host:headless'" in run.stderr
    script = Path('script/ci/cross_host_isolation.sh').read_text()
    assert 'ws: gazebo_ws' in script
    assert 'namespace=gzws' in script
    assert 'USER_GROUP=user' in script
    assert 'run --label ws=gazebo_ws' in script
    assert script.index('docker inspect') < script.index('nohup ./script/exec.sh')


def test_cross_host_config_gen_uses_mapped_uid():
    script = Path('script/ci/cross_host_isolation.sh').read_text()
    wrapper = script.split("<<'SH'\n", 1)[1].split('\nSH\n', 1)[0]
    env = dict(os.environ, GZ_PROBE_DOCKER='/bin/echo', GZ_PROBE_OWNER='test', CONFIG_GEN_IMAGE='fixture')
    args = ['run', '--rm', '-i', '--user', '1000000:1000000', 'fixture', 'tables', '--name', 'setup.toml', '-']
    for image, uid in [('fixture', '1000:1000'), ('other', '1000000:1000000')]:
        args[5] = image
        run = subprocess.run(['bash', '-c', wrapper, 'docker', *args], env=env, capture_output=True,
                             text=True, check=True, timeout=10)
        assert run.stdout.split() == ['run', '--label', 'ws=gazebo_ws', '--label', 'owner=test',
                                      '--rm', '-i', '--user', uid, *args[5:]]


def test_cross_host_probe_forwards_image_and_owner_over_ssh(tmp_path):
    remote_script = tmp_path / 'script/ci/cross_host_isolation.sh'
    remote_script.parent.mkdir(parents=True)
    remote_script.write_text(
        '#!/usr/bin/env bash\n'
        'case "$2" in\n'
        '  path) pwd -P ;;\n'
        '  preflight) printf "%s %s %s %s\\n" "${GZ_CI_OWNER:-unset}" "${GZ_HEADLESS_IMAGE:-unset}" '
        '"${CONFIG_GEN_IMAGE:-unset}" "${TOML_BRIDGE_IMAGE:-unset}" ;;\n'
        '  lan-ip) exit 97 ;;\n'
        'esac\n'
    )
    remote_script.chmod(0o755)
    ssh = tmp_path / 'ssh'
    ssh.write_text(
        '#!/usr/bin/env bash\n'
        'unset GZ_CI_OWNER GZ_HEADLESS_IMAGE CONFIG_GEN_IMAGE TOML_BRIDGE_IMAGE\n'
        'shift 3\n'
        'exec bash -c "$*"\n'
    )
    ssh.chmod(0o755)
    env = dict(
        os.environ, GZ_ISOLATION_SSH=str(ssh),
        GZ_CI_OWNER='integration-team', GZ_HEADLESS_IMAGE='fixture-headless:test',
        CONFIG_GEN_IMAGE='fixture:config-gen', TOML_BRIDGE_IMAGE='fixture:toml-bridge',
    )
    run = subprocess.run(
        ['script/ci/cross_host_isolation.sh', 'host-a', 'host-b', str(tmp_path)],
        env=env, capture_output=True, text=True, timeout=30,
    )
    assert run.stdout.splitlines()[1:] == [
        'integration-team fixture-headless:test fixture:config-gen fixture:toml-bridge',
    ] * 2
    assert run.returncode == 97
    for key in ('CONFIG_GEN_IMAGE', 'TOML_BRIDGE_IMAGE'):
        invalid = subprocess.run(
            run.args, env={**env, key: "bad'image"}, capture_output=True, text=True, timeout=10,
        )
        assert invalid.returncode == 2


def test_cross_host_cleanup_releases_reservations_in_both_directories(tmp_path, domain_reservations):
    checkout = tmp_path / 'checkout'
    (checkout / 'script/ci').mkdir(parents=True)
    for name in ('script/checkout_identity.sh', 'script/ci/cross_host_isolation.sh'):
        shutil.copy2(name, checkout / name)
    (checkout / '.cross-host-isolation').mkdir()
    foreign = tmp_path / 'foreign'
    foreign.mkdir()
    for directory in domain_reservations:
        (directory / 'gazebo-ros-domain-101').symlink_to(checkout.resolve())
        (directory / 'gazebo-ros-domain-100').symlink_to(foreign)
    docker = tmp_path / 'bin/docker'
    docker.parent.mkdir()
    docker.write_text('#!/bin/sh\nexit 0\n')
    docker.chmod(0o755)
    env = dict(os.environ, PATH=f'{docker.parent}:{os.environ["PATH"]}')
    run = subprocess.run(
        ['bash', 'script/ci/cross_host_isolation.sh', '--remote', 'cleanup'],
        cwd=checkout, env=env, capture_output=True, text=True, timeout=30,
    )
    assert run.returncode == 0, run.stdout + run.stderr
    assert not (checkout / '.cross-host-isolation').exists()
    for directory in domain_reservations:
        assert sorted(directory.iterdir()) == [directory / 'gazebo-ros-domain-100']


def test_random_ci_domain_never_returns_excluded():
    script = ('source script/checkout_identity.sh; '
              'for seed in $(seq 0 4095); do RANDOM=$seed; gazebo_random_ros_domain; done')
    run = subprocess.run(['bash', '-c', script], capture_output=True, text=True, check=True)
    domains = {int(line) for line in run.stdout.split()}
    assert 73 not in domains
    assert domains <= set(range(102))
    assert len(domains) == 101


@pytest.mark.parametrize('script', sorted(Path('script/ci').glob('*.sh')), ids=lambda path: path.name)
def test_ci_scripts_draw_domains_through_exclusion(script):
    assert 'RANDOM % 102' not in script.read_text()


def test_gz_up_rejects_retired_bridge_config(tmp_path):
    env = dict(os.environ, ROS_DOMAIN_ID='12', ROS_AUTOMATIC_DISCOVERY_RANGE='LOCALHOST',
               GZ_PARTITION='retired-bridge', GZ_BRIDGE_CONFIG='/config/bridge.yaml')
    gz = tmp_path / 'gz'
    gz.write_text('#!/bin/sh\nexit 97\n')
    gz.chmod(0o755)
    env['PATH'] = f'{tmp_path}:{os.environ["PATH"]}'
    run = subprocess.run(['bash', 'script/gz-up.sh', 'headless'], env=env,
                         capture_output=True, text=True, timeout=30)
    assert run.returncode not in (0, 97)
    assert 'GZ_BRIDGE_CONFIG' in run.stderr and 'GZ_IO_PLUGIN' in run.stderr


def test_localhost_network_defaults():
    import tomllib
    setup = tomllib.loads(Path('setup.toml').read_text())
    network = setup['network']
    assert network['mode'] == 'bridge'
    assert network['ipc'] == 'private'
    assert setup['stage:gui']['network.ipc'] == 'host'


@pytest.mark.parametrize('script,mode,networks', [
    ('ros_drive', 'LOCALHOST', ['bridge', 'container:first-id']),
    ('ros_drive', 'SUBNET', ['host', 'host']),
    ('ros_isolation', 'LOCALHOST', ['bridge', 'container:first-id']),
])
def test_ros_drive_network(tmp_path, domain_reservations, script, mode, networks):
    docker = tmp_path / 'docker'
    docker.write_text(
        '#!/bin/sh\n'
        'case "$1" in\n'
        '  run) if test -f "$LOG.first"; then printf "%s\\n" "$@" > "$LOG.second"; exit 97; fi\n'
        '       printf "%s\\n" "$@" > "$LOG.first"; echo first-id ;;\n'
        '  exec) echo "marker_0 marker_1" ;;\n'
        'esac\n'
    )
    docker.chmod(0o755)
    env = dict(os.environ, PATH=f'{tmp_path}:{os.environ["PATH"]}', LOG=str(tmp_path / 'args'),
               ROS_AUTOMATIC_DISCOVERY_RANGE=mode)
    run = subprocess.run(['bash', f'script/ci/{script}.sh'], env=env, capture_output=True, text=True)
    assert run.returncode == 97, run.stderr
    for role, network in zip(('first', 'second'), networks):
        args = (tmp_path / f'args.{role}').read_text().splitlines()
        assert args[args.index('--network') + 1] == network
        if script == 'ros_drive':
            assert f'ROS_AUTOMATIC_DISCOVERY_RANGE={mode}' in args
        assert not any(arg.startswith(('-p', '-P', '--publish')) for arg in args)


def test_network_switch_restores_localhost():
    def configure(mode):
        env = dict(ROS_AUTOMATIC_DISCOVERY_RANGE=mode, GZ_IP='127.0.0.1', GZ_WS_PORT='19002')
        services = {key: {'environment': env} for key in ('devel', 'gui', 'headless', 'test', 'stream')}
        result = subprocess.run(['python3', 'script/compose_network.py', '9002', '15173'],
                                input=json.dumps({'services': services}), text=True,
                                capture_output=True, check=True)
        return json.loads(result.stdout)['services']

    local = configure('LOCALHOST')
    for service in ('devel', 'gui', 'headless', 'test'):
        assert local[service] == {'network_mode': 'bridge'}
    assert local['stream'] == {'network_mode': 'bridge',
                               'ports': ['127.0.0.1:19002:19002', '127.0.0.1:15173:15173']}
    assert configure('SUBNET') == {name: {'network_mode': 'host'} for name in local}
    assert configure('LOCALHOST') == local


@pytest.mark.parametrize('service', ['devel', 'gui', 'headless', 'test', 'stream'])
@pytest.mark.parametrize('override', [{'GZ_IP': 'lan'}, {'GZ_RELAY': 'peer'}])
def test_localhost_rejects_lan_settings(service, override):
    env = {'ROS_AUTOMATIC_DISCOVERY_RANGE': 'LOCALHOST', 'GZ_IP': '127.0.0.1', **override}
    result = subprocess.run(['python3', 'script/compose_network.py', '9002', '5173'],
                            input=json.dumps({'services': {service: {'environment': env}}}),
                            text=True, capture_output=True)
    assert result.returncode != 0
    assert 'require SUBNET' in result.stderr


@pytest.mark.parametrize('target, mode, expected', [
    ('headless', 'LOCALHOST', {'network_mode': 'bridge'}),
    ('stream', 'LOCALHOST', {'network_mode': 'bridge',
                             'ports': ['127.0.0.1:19002:19002', '127.0.0.1:15173:15173']}),
    ('headless', 'SUBNET', {'network_mode': 'host'}),
    ('stream', 'SUBNET', {'network_mode': 'host'}),
])
def test_launcher_passes_network_overlay(tmp_path, target, mode, expected):
    (tmp_path / 'lib').symlink_to(Path('.base/dist/script/docker/lib').resolve())
    (tmp_path / 'run.sh').symlink_to(Path('script/run.sh').resolve())
    (tmp_path / 'script').mkdir()
    for name in ('host_yaml.sh', 'compose_network.py'):
        (tmp_path / 'script' / name).symlink_to(Path('script', name).resolve())
    (tmp_path / 'compose.yaml').touch()
    (tmp_path / '.env.generated').write_text('IMAGE_NAME=demo\nPROJECT_NAME=demo\nDOCKER_HUB_USER=local\n')
    docker = tmp_path / 'docker'
    docker.write_text("""#!/bin/bash
case " $* " in
  *" config "*) echo "$MODEL" ;;
  *" up "*)
    files=()
    while (( $# )); do
      if [[ $1 == -f ]]; then files+=("$2"); fi
      shift
    done
    [[ ${#files[@]} == 2 && ${files[0]} == "$PWD/compose.yaml" ]] || exit 1
    cat "${files[1]}" > "$CAPTURE" ;;
esac
""")
    docker.chmod(0o755)
    env = dict(GZ_IP='127.0.0.1', ROS_AUTOMATIC_DISCOVERY_RANGE=mode,
               GZ_WS_PORT='19002', SERVE_PORT='15173')
    capture = tmp_path / 'overlay.json'
    result = subprocess.run(['bash', 'run.sh', '-d', '-t', target], cwd=tmp_path,
                            env=dict(os.environ, PATH=f'{tmp_path}:{os.environ["PATH"]}',
                                     QUIET='1', CAPTURE=str(capture),
                                     MODEL=json.dumps({'services': {target: {'environment': env}}})),
                            text=True, capture_output=True)
    assert result.returncode == 0, result.stderr
    assert capture.is_file() and capture.read_text(), result.stderr
    assert json.loads(capture.read_text())['services'][target] == expected
