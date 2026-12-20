"""Run media.sh against a fake playerctl and on-screen notice."""
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/media.sh'
FAKE = '''#!/usr/bin/env bash
if [ "$1" = -l ]; then printf '%s' "$PLAYERS"; exit; fi
name="$2"; shift 2
case "$*" in
  status) [ "$name" = "$PLAYING" ] && echo Playing || echo Paused ;;
  position) echo "$POSITION" ;;
  *) echo "$name $*" >> "$LOG" ;;
esac
'''
FAKE_OSD = '''#!/usr/bin/env bash
echo "$2 $3" > "$OSD"
'''


spec = importlib.util.spec_from_file_location('media_osd', SCRIPT.with_name('media-osd.py'))
media_osd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(media_osd)


class TrackTests(unittest.TestCase):
    def test_blank_titles_are_ignored(self):
        self.assertIsNone(media_osd.parse_track('\t\n', 'brave.instance2'))

    def test_player_name_stands_in_for_a_missing_artist(self):
        self.assertEqual(media_osd.parse_track('Malvina\tBaby Jane\n', 'brave.instance2'),
                         ('Malvina', 'Baby Jane'))
        self.assertEqual(media_osd.parse_track('Clip\t\n', 'brave.instance2'), ('Clip', 'Brave'))

    def test_progress_needs_a_known_length(self):
        self.assertEqual(media_osd.parse_progress('30', '120'), 0.25)
        self.assertEqual(media_osd.parse_progress('130', '120'), 1.0)
        for length in ('', '0'):
            self.assertIsNone(media_osd.parse_progress('30', length))


class MediaTests(unittest.TestCase):
    def run_script(self, command, players=('web', 'ketai'), playing='', position='1.5'):
        with tempfile.TemporaryDirectory() as tmp:
            fake, log = Path(tmp, 'playerctl'), Path(tmp, 'log')
            fake.write_text(FAKE)
            fake.chmod(0o755)
            log.touch()
            osd, fake_osd = Path(tmp, 'osd'), Path(tmp, 'media-osd')
            fake_osd.write_text(FAKE_OSD)
            fake_osd.chmod(0o755)
            env = {**os.environ, 'PATH': f"{tmp}:{os.environ['PATH']}", 'LOG': str(log),
                   'PLAYERS': ''.join(f'{p}\n' for p in players), 'PLAYING': playing,
                   'POSITION': position, 'OSD': str(osd),
                   'MEDIA_OSD': str(fake_osd), 'XDG_RUNTIME_DIR': tmp}
            result = subprocess.run([SCRIPT, command], env=env, capture_output=True)
            self.osd = self.wait_for(osd) if players else ''
            return result.returncode, log.read_text().splitlines()

    @staticmethod
    def wait_for(path):
        for _ in range(100):
            if path.exists() and path.read_text():
                return path.read_text().strip()
            time.sleep(0.02)
        return ''

    def test_playing_player_wins_over_the_latest(self):
        self.assertEqual(self.run_script('next', playing='ketai'), (0, ['ketai next']))

    def test_latest_player_resumes_when_nothing_plays(self):
        self.assertEqual(self.run_script('play-pause'), (0, ['web play-pause']))

    def test_prev_restarts_the_track_unless_near_its_start(self):
        self.assertEqual(self.run_script('prev', position='42.0'), (0, ['web position 0']))
        self.assertEqual(self.run_script('prev', position='2.9'), (0, ['web previous']))

    def test_does_nothing_without_players(self):
        self.assertEqual(self.run_script('next', players=()), (0, []))
        self.assertEqual(self.osd, '')

    def test_notice_gets_the_action_and_the_player(self):
        for command, playing, shown in (
            ('next', 'ketai', 'next ketai'),
            ('prev', 'web', 'prev web'),
            ('play-pause', 'web', 'pause web'),
            ('play-pause', '', 'play web'),
        ):
            with self.subTest(command=command, playing=playing):
                self.run_script(command, playing=playing)
                self.assertEqual(self.osd, shown)


if __name__ == '__main__':
    unittest.main()
