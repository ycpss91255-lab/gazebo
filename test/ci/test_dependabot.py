from pathlib import Path

import yaml


def test_dependabot_groups_weekly_github_actions_updates():
    config = Path('.github/dependabot.yml')
    assert config.is_file()
    assert yaml.safe_load(config.read_text()) == {
        'version': 2,
        'updates': [
            {
                'package-ecosystem': 'github-actions',
                'directory': '/',
                'schedule': {'interval': 'weekly'},
                'open-pull-requests-limit': 1,
                'groups': {'github-actions': {'patterns': ['*']}},
            },
        ],
    }
