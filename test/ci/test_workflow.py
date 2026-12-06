import itertools
import os
from pathlib import Path
import subprocess
import unittest

import yaml


class WorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        workflow = Path('.github/workflows/main.yaml').read_text()
        # BaseLoader preserves GitHub Actions' "on" key as a string.
        cls.workflow = yaml.load(workflow, Loader=yaml.BaseLoader)
        cls.jobs = cls.workflow['jobs']

    def test_merge_queue_runs_the_same_required_checks(self):
        triggers = self.workflow['on']
        self.assertEqual(triggers.get('merge_group'), {'types': ['checks_requested']})
        self.assertNotIn('schedule', triggers)
        for trigger in ('pull_request', 'push', 'merge_group'):
            config = triggers[trigger] or {}
            self.assertNotIn('paths', config)
            self.assertNotIn('paths-ignore', config)
        self.assertEqual(self.jobs['call-docker-build']['with']['merge_group_same_repo'], 'true')
        self.assertEqual(self.jobs['ci-rollup']['if'], 'always()')
        self.assertEqual(
            set(self.jobs['ci-rollup']['needs']),
            {'call-docker-build', 'commit-attribution', 'stream-smoke', 'demo-video'},
        )

    def test_rollup_accepts_only_success_and_a_non_pr_demo_skip(self):
        self.assertIn('ci-rollup', self.jobs)
        command = self.jobs['ci-rollup']['steps'][0]['run']
        cases = ('success', 'failure', 'skipped', 'cancelled')
        all_success = dict.fromkeys(('ATTRIBUTION', 'DOCKER_BUILD', 'STREAM', 'DEMO'), 'success')
        for event, (job, result) in itertools.product(
            ('pull_request', 'merge_group', 'push', 'workflow_dispatch'),
            itertools.product(all_success, cases),
        ):
            with self.subTest(event=event, job=job, result=result):
                env = dict(os.environ, **all_success, EVENT_NAME=event)
                env[job] = result
                run = subprocess.run(['bash', '-e', '-c', command], env=env, capture_output=True, text=True)
                expected = result == 'success' or (job == 'DEMO' and result == 'skipped' and event != 'pull_request')
                self.assertEqual(run.returncode == 0, expected, run.stdout + run.stderr)


if __name__ == '__main__':
    unittest.main()
