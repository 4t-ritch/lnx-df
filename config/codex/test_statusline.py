import unittest

from config.codex import statusline


class UsageDisplayTests(unittest.TestCase):
    def test_remaining_percent_is_inverse_of_used_percent(self):
        self.assertEqual(statusline.remaining_percent(0), 100)
        self.assertEqual(statusline.remaining_percent(28), 72)
        self.assertEqual(statusline.remaining_percent(100), 0)

    def test_reset_hint_shows_hour_for_5h_and_weekday_day_for_7d(self):
        moment = statusline.time.mktime((2026, 12, 3, 14, 40, 0, 0, 0, -1))
        self.assertEqual(statusline.format_reset("five_hour", moment), "(14:40)")
        self.assertEqual(statusline.format_reset("seven_day", moment), "(Thu 03)")
        self.assertIsNone(statusline.format_reset("seven_day", None))

    def test_reset_uses_only_future_times(self):
        cache = {"seven_day": {"resets_at": 50}}
        self.assertEqual(statusline.resolve_reset(cache, "seven_day", {"resets_at": 200}, 100), 200)
        self.assertIsNone(statusline.resolve_reset(cache, "seven_day", None, 100))


if __name__ == "__main__":
    unittest.main()
