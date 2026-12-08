"""Launch an SDF world or YAML scene with a default or custom Gazebo driver."""

import argparse
import importlib.util
from pathlib import Path
import sys

from .driver import DefaultWorldDriver, GzDriver


def load_driver_class(driver_path):
    path = Path(driver_path).resolve()
    spec = importlib.util.spec_from_file_location('_gz_scene_driver', path)
    if spec is None or spec.loader is None:
        raise ValueError(f'Cannot load Python driver from {path}')
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    finally:
        del sys.modules[spec.name]
    classes = {
        cls for cls in vars(module).values()
        if isinstance(cls, type) and cls.__module__ == spec.name and issubclass(cls, GzDriver)
    }
    if len(classes) != 1:
        raise ValueError(f'{path} must define exactly one GzDriver subclass, found {len(classes)}')
    return classes.pop()


def build_driver(world_path, driver_path=None):
    if driver_path is None:
        return DefaultWorldDriver(world_path)
    driver = load_driver_class(driver_path)()
    if not driver.WORLD:
        driver.WORLD = world_path
    return driver


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('world', help='SDF world or YAML scene')
    parser.add_argument('--driver', help='Python file defining one GzDriver subclass')
    parser.add_argument('--stage', choices=('headless', 'stream'), default='headless')
    args = parser.parse_args(argv)
    driver = build_driver(args.world, args.driver)
    driver.stage = args.stage
    return driver.run()


if __name__ == '__main__':
    sys.exit(main())
