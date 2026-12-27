import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


workspace = load("workspace")
pip = load("pip-scroll")
overview = load("overview-keys")


def ws(number, name=None, output="A"):
    return {"id": number * 10, "idx": number, "name": name, "output": output}


class WorkspaceTest(unittest.TestCase):
    def test_nth_skips_other_outputs_and_clamps(self):
        items = [ws(2), ws(1, "1"), ws(1, "x", "B")]
        self.assertEqual(workspace.nth_workspace(items, "A", 2)["id"], 20)
        self.assertEqual(workspace.nth_workspace(items, "A", 9)["id"], 20)

    def test_swap_target_prefers_the_name_over_the_position(self):
        items = [ws(1, "2"), ws(2, "1"), ws(3), ws(1, None, "B")]
        self.assertEqual(workspace.swap_target(items, "A", 1)["id"], 20)
        self.assertEqual(workspace.swap_target(items, "B", 2)["id"], 10)
        self.assertEqual(workspace.swap_target(items, "A", 3)["id"], 30)

    def swap(self, items, here, there):
        """Run a swap against a fake niri and return its (id, name) rows in order."""
        rows = [[w["id"], w["name"]] for w in items]

        def fake(kind, **fields):
            target = (fields.get("reference") or fields.get("workspace"))["Id"]
            row = next(r for r in rows if r[0] == target)
            if kind == "MoveWorkspaceToIndex":
                rows.remove(row)
                rows.insert(fields["index"] - 1, row)
            else:
                name = fields.get("name")
                self.assertNotIn(name, [r[1] for r in rows if r[1]])
                row[1] = name

        with mock.patch.object(workspace, "action", fake):
            workspace.swap(here, there)
        return [tuple(r) for r in rows]

    def test_swap_exchanges_positions_and_names_both_ways(self):
        items = [ws(1, "1"), ws(2, "2"), ws(3, "3"), ws(4)]
        expected = [(30, "1"), (20, "2"), (10, "3"), (40, None)]
        self.assertEqual(self.swap(items, items[0], items[2]), expected)
        self.assertEqual(self.swap(items, items[2], items[0]), expected)

    def test_swap_with_an_unnamed_workspace_hands_over_the_name(self):
        items = [ws(1, "1"), ws(2, "2"), ws(3)]
        self.assertEqual(self.swap(items, items[0], items[2]), [(30, "1"), (20, "2"), (10, None)])

    def test_swap_ignores_itself_and_other_monitors(self):
        items = [ws(1, "1"), ws(2, "2")]
        unchanged = [(10, "1"), (20, "2")]
        self.assertEqual(self.swap(items, items[0], items[0]), unchanged)
        self.assertEqual(self.swap(items, items[0], ws(1, "3", "B")), unchanged)

    def test_next_output_goes_left_to_right_and_wraps(self):
        outputs = {n: {"name": n, "logical": {"x": x, "y": 0}} for n, x in (("B", 1920), ("A", 0))}
        self.assertEqual(workspace.next_output(outputs, "A"), "B")
        self.assertEqual(workspace.next_output(outputs, "B"), "A")


class OverviewKeysTest(unittest.TestCase):
    def test_hjkl_matches_the_arrows_even_with_caps_lock(self):
        for letter, arrow in zip("hjkl", ("Left", "Down", "Up", "Right")):
            self.assertIsNotNone(overview.action_for(arrow, False))
            self.assertEqual(overview.action_for(letter, False), overview.action_for(arrow, False))
            self.assertEqual(overview.action_for(letter.upper(), False), overview.action_for(arrow, False))

    def test_niri_keys_that_close_the_overview_still_do(self):
        for key in ("Escape", "Return"):
            self.assertEqual(overview.action_for(key, False), "CloseOverview")

    def test_other_keys_and_shortcuts_do_nothing(self):
        self.assertIsNone(overview.action_for("a", False))
        self.assertIsNone(overview.action_for("h", True))


class PipTest(unittest.TestCase):
    def below(self, idx, *occupied, spaces=6):
        items = [
            {**ws(i, str(i) if i <= 5 else None), "is_focused": i == idx,
             "active_window_id": 1 if i in occupied else None}
            for i in range(1, spaces + 1)
        ]
        target = workspace.workspace_below(items, items[idx - 1])
        return target and target["idx"]

    def test_scroll_down_reaches_empty_workspaces_up_to_the_fifth(self):
        self.assertEqual([self.below(i) for i in range(1, 5)], [2, 3, 4, 5])

    def test_scroll_down_enters_later_workspaces_only_with_windows(self):
        self.assertIsNone(self.below(5))
        self.assertEqual(self.below(5, 6, spaces=7), 6)
        self.assertIsNone(self.below(6, 6, spaces=7))
        self.assertIsNone(self.below(6))

    def test_scroll_down_on_another_monitor_counts_its_own_workspaces(self):
        items = [
            {**ws(i, None, "B"), "is_focused": i == 1, "active_window_id": None} for i in (1, 2)
        ] + [{**ws(2, "2"), "is_focused": False, "active_window_id": 1}]
        self.assertEqual(workspace.workspace_below(items, items[0]), items[1])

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


class SendShortcutTest(unittest.TestCase):
    def send(self, action, app_id, clipboard="text/plain"):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder, "log")
            for name, body in (
                ("niri", f"echo '{{\"app_id\": \"{app_id}\"}}'"),
                ("wl-paste", f"echo '{clipboard}'"),
                ("wtype", f'echo "$*" > "{log}"'),
            ):
                fake = Path(folder, name)
                fake.write_text(f"#!/bin/sh\n{body}\n")
                fake.chmod(0o755)
            env = {**os.environ, "PATH": f"{folder}:{os.environ['PATH']}"}
            subprocess.run([SCRIPTS / "send-shortcut.sh", action], env=env, check=True)
            return log.read_text().strip() if log.exists() else None

    def test_apps_get_ctrl(self):
        keys = {"copy": "c", "cut": "x", "paste": "v", "undo": "z", "redo": "y",
                "new-tab": "t", "close-tab": "w", "select-all": "a", "reload": "r"}
        for action, key in keys.items():
            self.assertEqual(self.send(action, "brave-browser"), f"-M ctrl -k {key}")

    def test_terminals_get_ctrl_shift(self):
        for action, key in {"copy": "c", "paste": "v", "new-tab": "t", "close-tab": "w"}.items():
            self.assertEqual(self.send(action, "kitty"), f"-M ctrl -M shift -k {key}")
        self.assertEqual(self.send("cut", "kitty"), "-M ctrl -k x")

    def test_terminals_get_ctrl_v_for_an_image_without_text(self):
        self.assertEqual(self.send("paste", "kitty", "text/html\nimage/png"), "-M ctrl -k v")
        self.assertEqual(self.send("paste", "kitty", "image/png\ntext/plain;charset=utf-8"),
                         "-M ctrl -M shift -k v")
        self.assertEqual(self.send("copy", "kitty", "image/png"), "-M ctrl -M shift -k c")
        self.assertEqual(self.send("paste", "brave-browser", "image/png"), "-M ctrl -k v")

    def test_terminals_never_get_undo_redo_select_all_or_reload(self):
        for action in ("undo", "redo", "select-all", "reload"):
            self.assertIsNone(self.send(action, "kitty"))


if __name__ == "__main__":
    unittest.main()
