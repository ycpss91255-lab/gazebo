import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class ContainerIsolationTests(unittest.TestCase):
    def test_simulation_runs_are_isolated_on_the_host_network(self):
        cases = (
            ('script/ci/stream_smoke.sh',),
            ('script/ci/record_pendulum.sh', '/unused-capture'),
        )
        for command in cases:
            with self.subTest(script=command[0]), tempfile.TemporaryDirectory() as directory:
                scratch = Path(directory)
                docker = scratch / 'docker'
                # Stop after the first container launch and capture its arguments.
                docker.write_text(
                    '#!/usr/bin/env python3\n'
                    'import json, os, sys\n'
                    'if sys.argv[1] == "run":\n'
                    '    with open(os.environ["LAUNCH_ARGS"], "w") as output:\n'
                    '        json.dump(sys.argv[2:], output)\n'
                    '    sys.exit(97)\n'
                )
                docker.chmod(0o755)
                npm = scratch / 'npm'
                npm.write_text('#!/bin/sh\nexit 0\n')
                npm.chmod(0o755)
                output = scratch / 'launch.json'
                env = dict(
                    os.environ, PATH=f'{scratch}:{os.environ["PATH"]}',
                    LAUNCH_ARGS=str(output), GZ_SMOKE_IMAGE='stub-sim',
                    GZ_DEMO_IMAGE='stub-sim', VIEWER_IMAGE='stub-viewer',
                    GITHUB_ACTIONS='true',
                )
                run = subprocess.run(['bash', *command], env=env, capture_output=True, text=True)
                self.assertEqual(run.returncode, 97, run.stdout + run.stderr)
                self.assertTrue(output.exists(), 'an explicit image should go straight to container launch')
                args = json.loads(output.read_text())
                self.assertIn('owner=gazebo-ci', args)
                name = args[args.index('--name') + 1]
                self.assertIn(f'GZ_PARTITION={name}', args)
                self.assertRegex(' '.join(args), r'ROS_DOMAIN_ID=(?:[0-9]{1,2}|10[01]) ')
                self.assertNotIn('GZ_WS_PORT=9002', args)


if __name__ == '__main__':
    unittest.main()
