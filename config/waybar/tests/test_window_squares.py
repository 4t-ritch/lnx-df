import importlib.util
import json
import unittest
from pathlib import Path

PATH = Path(__file__).resolve().parents[1] / "scripts" / "window-squares.py"
spec = importlib.util.spec_from_file_location("window_squares", PATH)
squares = importlib.util.module_from_spec(spec)
spec.loader.exec_module(squares)


def client(address, x, workspace=1):
    return {"address": address, "at": [x, 0], "workspace": {"id": workspace}}


class WindowSquaresTest(unittest.TestCase):
    def test_orders_by_column_and_ignores_other_workspaces(self):
        clients = [client("b", 900), client("a", 0), client("c", 0, workspace=2)]
        self.assertEqual(squares.visible_windows(clients, 1, "b"), ["a", "b"])

    def test_active_window_stays_visible_when_windows_exceed_slots(self):
        clients = [client(str(n), n) for n in range(squares.SLOTS + 3)]
        last = str(squares.SLOTS + 2)
        visible = squares.visible_windows(clients, 1, last)
        self.assertEqual(len(visible), squares.SLOTS)
        self.assertIn(last, visible)

    def test_marks_active_slot_and_empties_unused_slots(self):
        slots = [json.loads(line) for line in squares.render(["a", "b"], "b")]
        self.assertEqual([s["class"] for s in slots[:2]], ["inactive", "active"])
        self.assertEqual([s["text"] for s in slots], [squares.SQUARE] * 2 + [""] * (squares.SLOTS - 2))

    def test_niri_windows_follow_column_order_with_floating_last(self):
        def window(number, position):
            return {"id": number, "workspace_id": 1, "layout": {"pos_in_scrolling_layout": position}}
        clients = squares.niri_clients([window(1, None), window(2, [2, 1]), window(3, [1, 2]), window(4, [1, 1])])
        self.assertEqual(squares.visible_windows(clients, 1, 2), [4, 3, 2, 1])

    def test_every_slot_has_a_module(self):
        bar = json.loads((PATH.parents[1] / "config.jsonc").read_text())[0]
        modules = [f"custom/window#{n}" for n in range(1, squares.SLOTS + 1)]
        self.assertEqual(bar["group/windows"]["modules"], ["custom/windows-daemon", *modules])
        for module in modules:
            self.assertIn(module, bar)


if __name__ == "__main__":
    unittest.main()
