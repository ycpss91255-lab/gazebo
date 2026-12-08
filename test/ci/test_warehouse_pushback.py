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

    def test_robot_pusher_reaches_the_first_pallet_from_the_approach_lane(self):
        scene = load_scene(EXAMPLE / "warehouse_pushback.yaml")
        robot, _, first_pallet, *_ = to_spawn_specs(scene, (EXAMPLE,))
        self.assertAlmostEqual(robot.xyz[0], first_pallet.xyz[0])
        self.assertLess(robot.xyz[1], first_pallet.xyz[1])
        self.assertAlmostEqual(robot.rpy[2], 90)
        model = ET.parse(EXAMPLE / "models/warehouse_robot.sdf")
        pusher = model.find('.//collision[@name="pallet_pusher"]')
        self.assertIsNotNone(pusher)
        x, _, z, *_ = map(float, pusher.findtext("pose").split())
        self.assertGreater(x, .31)
        height = float(pusher.findtext("geometry/box/size").split()[2])
        self.assertGreater(robot.xyz[2] + z - height / 2, .76)
        self.assertAlmostEqual(robot.xyz[2] + z, first_pallet.xyz[2], delta=.05)

    def test_deck_and_pallet_feet_allow_the_robot_to_slide_the_load(self):
        models = EXAMPLE / "models"
        for model, contacts in (("push_back.sdf", ("deck",)),
                                ("warehouse_pallet.sdf", ("left_foot", "right_foot"))):
            root = ET.parse(models / model)
            for name in contacts:
                contact = root.find(f'.//collision[@name="{name}"]')
                friction = contact.findtext("surface/friction/ode/mu")
                self.assertIsNotNone(friction)
                self.assertLessEqual(float(friction), .15)
