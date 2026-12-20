import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PATH = Path(__file__).resolve().parents[1] / "apply-shortcuts.py"
spec = importlib.util.spec_from_file_location("apply_shortcuts", PATH)
brave = importlib.util.module_from_spec(spec)
spec.loader.exec_module(brave)

CURRENT = {"39001": ["Control+KeyL", "Alt+KeyD"], "34014": ["Control+KeyT"]}
APPLIED = {"39001": ["Control+KeyL"], "34014": ["Control+KeyT"], "34027": ["Alt+KeyD"]}


class ApplyShortcutsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.preferences = Path(folder.name, "Default/Preferences")
        self.preferences.parent.mkdir()
        self.write({"profile": {"name": "Añil"}, "brave": {"accelerators": CURRENT}})
        self.root = Path(folder.name)

    def write(self, data):
        self.preferences.write_text(json.dumps(data), encoding="utf-8")
        self.preferences.chmod(0o600)

    def read(self):
        return json.loads(self.preferences.read_text(encoding="utf-8"))

    def run_main(self, *args, running=False):
        output = io.StringIO()
        with mock.patch.object(brave, "PROFILES", self.root), \
                mock.patch.object(brave, "is_running", return_value=running), \
                mock.patch("sys.argv", ["apply", *args]), contextlib.redirect_stdout(output):
            brave.main()
        return output.getvalue()

    def test_applies_once_and_keeps_everything_else(self):
        self.assertIn("updated", self.run_main())
        self.assertEqual(self.read(), {"profile": {"name": "Añil"}, "brave": {"accelerators": APPLIED}})
        self.assertEqual(self.preferences.stat().st_mode & 0o777, 0o600)
        self.assertEqual([p.name for p in self.preferences.parent.iterdir()], ["Preferences"])
        self.assertIn("up to date", self.run_main())

    def test_refuses_while_brave_runs(self):
        before = self.preferences.read_bytes()
        with self.assertRaises(SystemExit):
            self.run_main(running=True)
        self.assertEqual(self.preferences.read_bytes(), before)

    def test_check_never_writes(self):
        before = self.preferences.read_bytes()
        self.assertIn("differs", self.run_main("--check", running=True))
        self.assertEqual(self.preferences.read_bytes(), before)

    def test_skips_a_profile_without_shortcuts(self):
        self.write({"brave": {}})
        self.assertIn("skipped", self.run_main())
        self.assertEqual(self.read(), {"brave": {}})


if __name__ == "__main__":
    unittest.main()
