from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "framework"))

from gz_devkit.scene import build_world, load_scene, to_spawn_specs

EXAMPLE = Path(__file__).resolve().parents[2] / "example"


class WarehousePushbackTest(unittest.TestCase):
    def test_scene_spawns_robot_fixture_and_three_pallets(self):
        scene = load_scene(EXAMPLE / "warehouse_pushback.yaml")
        specs = to_spawn_specs(scene, (EXAMPLE,))
        self.assertEqual([spec.name for spec in specs], [
            "warehouse_robot", "push_back", "pallet_0", "pallet_1", "pallet_2",
        ])
        self.assertEqual([spec.xyz for spec in specs[-3:]], [
            (3, .5, .8), (3, .7, .8), (3, .9, .8),
        ])
        world = build_world(scene, (EXAMPLE,)).find("world")
        self.assertEqual(world.attrib["name"], "warehouse_pushback")
        self.assertIsNotNone(world.find('plugin[@name="gz::sim::systems::Imu"]'))

    def test_robot_model_exposes_the_three_sensor_types(self):
        robot = ET.parse(EXAMPLE / "models/warehouse_robot.sdf")
        self.assertEqual({sensor.get("type") for sensor in robot.findall(".//sensor")},
                         {"camera", "gpu_lidar", "imu"})
