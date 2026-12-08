"""Exit after the public scene recipe has booted the expected world."""

from gz_devkit import GzDriver


class RecipeDriver(GzDriver):
    def setup(self, world):
        assert world == 'pendulum'
        print('Scene recipe booted pendulum')

    def main(self):
        pass
