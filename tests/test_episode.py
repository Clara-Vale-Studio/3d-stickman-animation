"""Offline smoke tests. No downloads or local installations required."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).resolve().parents[1] / 'scripts/episode.py'


class EpisodeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / 'A new episode'
        self.cli('new')

    def cli(self, mode, success=True):
        result = subprocess.run([sys.executable, CLI, mode, self.root], cwd=self.root.parent,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return result.stderr

    def test_offline(self):
        self.assertTrue((self.root / 'blender/lib_world.py').exists())
        self.cli('draft')
        self.cli('board')
        timing = json.loads((self.root / 'voice/words.json').read_text())
        self.assertTrue(timing['draft'])
        beats = timing['segments']
        self.assertEqual(len(beats), 10)
        self.assertTrue(all(a['end'] < b['t0'] for a, b in zip(beats, beats[1:])))
        self.assertLess(beats[-1]['end'], timing['total'])
        html = (self.root / 'storyboard.html').read_text(encoding='utf-8')
        self.assertEqual(html.count('<article>'), len(beats))
        self.assertIn('recorded audio', self.cli('render', False))

    def test_protect_existing(self):
        target = self.root / 'voice/words.json'
        data = '{"segments":[]}'
        target.write_text(data)
        self.cli('new', False)
        self.cli('draft', False)
        self.assertEqual(target.read_text(), data)

    def test_custom_story(self):
        cfg = self.root / 'voice/script.json'
        cfg.write_text(json.dumps({'segments':[dict(id='open',text='你好 <script>!',gap=.4)]}))
        self.cli('draft')
        self.cli('board')
        html = (self.root / 'storyboard.html').read_text(encoding='utf-8')
        self.assertIn('你好 &lt;script&gt;!', html)
        cfg.write_text(cfg.read_text().replace('open', 'close'))
        self.cli('board', False)


if __name__ == '__main__':
    unittest.main()
