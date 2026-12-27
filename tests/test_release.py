# SPDX-License-Identifier: GPL-3.0-or-later
import importlib.util
import tempfile
import unittest
from pathlib import Path
import engine
import convert20
import stills

root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('setup_windows', root / 'tools/install.py')
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)


class Release(unittest.TestCase):
    def test_bad_cache_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            cache = Path(folder)
            (cache / 'python.zip').write_bytes(b'wrong')
            with self.assertRaisesRegex(ValueError, 'SHA256'):
                setup.install(cache, cache)
            self.assertFalse((cache / 'runtime').exists())

    def test_capture_time(self):
        x = {'clip': {'segments': '[[1,4],[12,21]]'}}
        self.assertEqual(stills.source_time(x, 3500000, True), 12500000)
        self.assertEqual(stills.source_time(x, 3500000, False), 3500000)
        with self.assertRaises(ValueError):
            stills.source_time(x, 15000000, True)

    def test_timestamp(self):
        self.assertEqual(stills.timecode(3600123000), '01:00:00.123')

    def test_portrait_with_mixed_audio(self):
        profiles = [(720, 1280, 30, 'h264', False), (1920, 1080, 25, 'hevc', True)]
        config = convert20.plan(dict(convert20.DEFAULT, resolution=1080), profiles)
        self.assertEqual((config['width'], config['height'], config['rate']), (1080, 1920, 30))
        self.assertTrue(config['sound'])

    def test_invalid_metadata_paths(self):
        for name in ['relative.mp4', str(root / 'bad\nname')]:
            with self.assertRaises(ValueError):
                engine.readtags([name])
