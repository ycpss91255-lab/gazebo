import hashlib
from pathlib import Path
import sys
from xml.etree import ElementTree as ET

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'framework'))

from gz_devkit.scene import build_world


def world(**environment):
    return build_world({'environment': environment}, []).find('world')


def test_default_scene_bytes():
    expected = '661e93781e845d234da140cfa201efadb511945d5d0be9d7fd402d49df89e689'
    for environment in ({}, {'light': True, 'ground_plane': True}):
        sdf = build_world({'environment': environment}, [])
        assert hashlib.sha256(ET.tostring(sdf)).hexdigest() == expected


def test_light_fields_and_override_precedence():
    light = dict(intensity=2, color=[1, 0.5, 0], direction=[1, 0, -1])
    sun = world(light=light).find('light')
    assert sun.findtext('intensity') == '2'
    assert sun.findtext('diffuse') == '1 0.5 0 1'
    assert sun.findtext('direction') == '1 0 -1'
    light['spawn_overrides'] = dict(intensities=0.5, colors=[0, 1, 0], direction=[0, 0, -1])
    sun = world(light=light).find('light')
    assert sun.findtext('intensity') == '0.5'
    assert sun.findtext('diffuse') == '0 1 0 1'
    assert sun.findtext('direction') == '0 0 -1'


def test_environment_visibility():
    scene = world(light={'spawn_overrides': {'visible': False}}, ground_overrides={'visible': False})
    assert scene.find('light') is None
    assert scene.find('.//visual') is None
    assert scene.find('.//collision') is not None


@pytest.mark.parametrize('size,shape', [([12, 7], 'plane'), ([12, 7, 0.2], 'box')])
def test_ground_size(size, shape):
    link = world(ground_overrides={'size': size}).find('model/link')
    for part in ('visual', 'collision'):
        assert link.findtext(f'{part}/geometry/{shape}/size') == ' '.join(map(str, size))
    if shape == 'box':
        assert link.findtext('pose') == '0 0 -0.1 0 0 0'


def test_custom_ground(tmp_path):
    (tmp_path / 'floor.sdf').write_text('<sdf version="1.9"><model name="floor"><link name="tile">'
                                        '<visual name="top"/></link></model></sdf>')
    options = {'usd_path': 'package://floor.sdf'}
    scene = {'environment': {'ground_overrides': options}}
    sdf = build_world(scene, [tmp_path])
    assert sdf.findtext('world/include/uri') == 'model://floor.sdf'
    assert sdf.findtext('world/include/static') == 'true'
    assert sdf.find('world/model') is None
    options['visible'] = False
    sdf = build_world(scene, [tmp_path], staging_dir=tmp_path)
    assert sdf.findtext('world/include/uri') == (tmp_path / 'hidden-0.sdf').as_uri()


@pytest.mark.parametrize('key,value', [
    ('intensity', True), ('intensity', -1), ('color', 'red'), ('color', [1, 0, 2]),
    ('direction', [0, 0, 0]), ('direction', [0, 1, float('nan')]),
])
def test_invalid_light(key, value):
    with pytest.raises(ValueError, match=key):
        world(light={key: value})


@pytest.mark.parametrize('key,value', [
    ('intensities', '2'), ('colors', [0, True, 0]), ('direction', [1, 2]), ('visible', 1),
])
def test_invalid_light_overrides(key, value):
    with pytest.raises(ValueError, match=key):
        world(light={'spawn_overrides': {key: value}})


@pytest.mark.parametrize('key,value', [
    ('size', [1]), ('size', [1, 0]), ('size', [1, '2']), ('visible', 'true'),
    ('usd_path', 42), ('usd_path', ''), ('usd_path', 'https://example.org/floor'),
    ('usd_path', 'file://remote/floor.sdf'),
])
def test_invalid_ground(key, value):
    with pytest.raises(ValueError, match=key):
        world(ground_overrides={key: value})


@pytest.mark.parametrize('key', ['labels', 'taxonomy', 'scales'])
def test_unavailable_spawn_keys(key, tmp_path):
    (tmp_path / 'robot.sdf').touch()
    overrides = {key: None}
    for scene in (
        {'robot': {'model': 'robot.sdf', 'spawn_overrides': overrides}},
        {'environment': {'ground_plane': False, 'ground_overrides': overrides}},
        {'environment': {'light': {'spawn_overrides': overrides}}},
    ):
        with pytest.raises(ValueError, match=f'{key}.*not available in Gazebo'):
            build_world(scene, [tmp_path])


@pytest.mark.parametrize('light,key', [({'angle': 1}, 'angle'), ({'spawn_overrides': {'angles': 1}}, 'angles')])
def test_unavailable_angular_diameter(light, key):
    with pytest.raises(ValueError, match=f'{key}.*not available in Gazebo'):
        world(light=light)


@pytest.mark.parametrize('environment,allowed', [
    ({'light': {'bad': 1}}, 'color, direction, intensity, spawn_overrides'),
    ({'light': {'spawn_overrides': {'bad': 1}}}, 'colors, direction, intensities, visible'),
    ({'ground_overrides': {'bad': 1}}, 'size, usd_path, visible'),
])
def test_unknown_environment_options(environment, allowed):
    with pytest.raises(ValueError, match=f'bad.*allowed: {allowed}'):
        world(**environment)


@pytest.mark.parametrize('entry', ['robot', 'objects'])
def test_invalid_override_precedes_model_lookup(entry):
    model = {'model': 'missing.sdf', 'spawn_overrides': {'scales': [1, 1, 1]}}
    with pytest.raises(ValueError, match='scales.*not available in Gazebo'):
        build_world({entry: model if entry == 'robot' else [model]}, [])


@pytest.mark.parametrize('environment', [
    {'light': 'yes'}, {'light': {'spawn_overrides': []}}, {'ground_overrides': None},
])
def test_override_mapping_types(environment):
    with pytest.raises(ValueError, match='mapping'):
        world(**environment)


def test_custom_ground_size_conflict():
    with pytest.raises(ValueError, match='size.*usd_path'):
        world(ground_overrides={'size': [2, 4], 'usd_path': 'floor.sdf'})


@pytest.mark.parametrize('light', [None, False, 0, {}])
def test_falsy_light_disables_sun(light):
    assert world(light=light).find('light') is None


def test_disabled_ground_ignores_custom_model():
    scene = world(ground_plane=False, ground_overrides={'usd_path': 'package://missing.sdf'})
    assert scene.find('model') is None
    assert scene.find('include') is None
