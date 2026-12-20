"""Run media.sh against a fake playerctl."""
import os
from pathlib import Path
import subprocess
import tempfile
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


class MediaTests(unittest.TestCase):
    def run_script(self, command, players=('web', 'ketai'), playing='', position='1.5'):
        with tempfile.TemporaryDirectory() as tmp:
            fake, log = Path(tmp, 'playerctl'), Path(tmp, 'log')
            fake.write_text(FAKE)
            fake.chmod(0o755)
            log.touch()
            env = {**os.environ, 'PATH': f"{tmp}:{os.environ['PATH']}", 'LOG': str(log),
                   'PLAYERS': ''.join(f'{p}\n' for p in players), 'PLAYING': playing,
                   'POSITION': position}
            result = subprocess.run([SCRIPT, command], env=env, capture_output=True)
            return result.returncode, log.read_text().splitlines()

    def test_playing_player_wins_over_the_latest(self):
        self.assertEqual(self.run_script('next', playing='ketai'), (0, ['ketai next']))

    def test_latest_player_resumes_when_nothing_plays(self):
        self.assertEqual(self.run_script('play-pause'), (0, ['web play-pause']))

    def test_prev_restarts_the_track_unless_near_its_start(self):
        self.assertEqual(self.run_script('prev', position='42.0'), (0, ['web position 0']))
        self.assertEqual(self.run_script('prev', position='2.9'), (0, ['web previous']))

    def test_does_nothing_without_players(self):
        self.assertEqual(self.run_script('next', players=()), (0, []))


if __name__ == '__main__':
    unittest.main()
