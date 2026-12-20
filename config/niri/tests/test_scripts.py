import importlib.util
import sys
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


workspace = load("workspace")
pip = load("pip-scroll")


def ws(number, name=None, output="A"):
    return {"id": number * 10, "idx": number, "name": name, "output": output}


class WorkspaceTest(unittest.TestCase):
    def test_nth_skips_scratchpad_and_other_outputs_and_clamps(self):
        items = [ws(3), ws(1, "1"), ws(2, "magic"), ws(1, "x", "B")]
        self.assertEqual(workspace.nth_workspace(items, "A", 2)["id"], 30)
        self.assertEqual(workspace.nth_workspace(items, "A", 9)["id"], 30)


class PipTest(unittest.TestCase):
    def test_resize_keeps_ratio_and_stays_within_limits(self):
        area = (1920, 1080)
        self.assertEqual(pip.resized((480, 270), 48, area), (528, 297))
        self.assertEqual(pip.resized((240, 135), -48, area), (240, 135))
        self.assertLessEqual(pip.resized((1890, 1063), 48, area)[1], 1064)

    def test_only_floating_brave_pip_matches(self):
        window = {"app_id": "brave-browser", "title": "Picture in picture", "is_floating": True}
        self.assertTrue(pip.is_pip(window))
        self.assertFalse(pip.is_pip({**window, "is_floating": False}))
        self.assertFalse(pip.is_pip(None))


if __name__ == "__main__":
    unittest.main()
