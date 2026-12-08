import re
from pathlib import Path


def headings(path):
    pattern = r'^<a name="([a-z0-9-]+)"></a>\n\n(#{1,6}) '
    return [(level, anchor) for anchor, level in re.findall(pattern, path.read_text(), re.M)]


def test_localized_readmes_share_heading_ids():
    for paths in (
        [Path('README.md'), *sorted(Path('doc').glob('README.*.md'))],
        sorted(Path('example/ros2').glob('README*.md')),
    ):
        assert len(paths) == 4
        expected = headings(paths[0])
        assert expected
        for path in paths:
            assert expected == headings(path), path
            heading_count = len(re.findall(r'^#{1,6} ', path.read_text(), re.MULTILINE))
            assert heading_count == len(expected), path
        assert ('##', 'container-permissions') in expected or paths[0].parent.name == 'ros2'
