from __future__ import annotations

import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gotham.memory import secure
from gotham.paths import app_data_dir, memory_dir


def _env_with(**values):
    env = {k: v for k, v in os.environ.items() if k not in ("GOTHAM_HOME", "LOCALAPPDATA", "XDG_DATA_HOME")}
    env.update(values)
    return env


class TestPlatformPaths(unittest.TestCase):
    def test_explicit_home_wins(self):
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.dict(os.environ, _env_with(GOTHAM_HOME=d), clear=True):
                self.assertEqual(app_data_dir(), Path(d))
                self.assertEqual(memory_dir(), Path(d) / "memory")

    def test_localappdata_preserved(self):
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.dict(os.environ, _env_with(LOCALAPPDATA=d), clear=True):
                self.assertEqual(app_data_dir(), Path(d) / "Gotham")

    @unittest.skipUnless(sys.platform == "darwin", "macOS default path")
    def test_macos_default_path(self):
        with mock.patch.dict(os.environ, _env_with(), clear=True):
            self.assertEqual(app_data_dir(), Path.home() / "Library" / "Application Support" / "Gotham")


class TestSecureStorage(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.dict(os.environ, _env_with(GOTHAM_HOME=d), clear=True):
                raw = secure.protect(b"gotham secret value")
                self.assertEqual(secure.unprotect(raw), b"gotham secret value")
                if sys.platform in ("win32", "darwin"):
                    self.assertNotIn(b"gotham secret value", raw, "stored data must be encrypted")

    @unittest.skipUnless(sys.platform == "darwin", "macOS key file")
    def test_macos_key_permissions(self):
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.dict(os.environ, _env_with(GOTHAM_HOME=d), clear=True):
                secure.protect(b"x")
                key = Path(d) / "vault.key"
                self.assertTrue(key.exists())
                self.assertEqual(stat.S_IMODE(key.stat().st_mode), 0o600)


class TestMacCameraSupport(unittest.TestCase):
    def test_camera_module_imports(self):
        from gotham.sources import discovery
        self.assertTrue(callable(discovery.open_camera))
        self.assertTrue(callable(discovery.discover_cameras))

    @unittest.skipUnless(sys.platform == "darwin", "AVFoundation is macOS-only")
    def test_backend_label(self):
        from gotham.sources.discovery import CameraInfo
        self.assertEqual(CameraInfo(0, "FaceTime HD Camera").backend, "AVFOUNDATION")

    @unittest.skipUnless(sys.platform == "darwin", "AVFoundation is macOS-only")
    def test_open_camera_uses_avfoundation(self):
        from gotham.sources import discovery
        with mock.patch.object(discovery.cv2, "VideoCapture") as video_capture:
            video_capture.return_value.isOpened.return_value = True
            discovery.open_camera(discovery.CameraInfo(2, "FaceTime HD Camera"), 1280, 720)
            video_capture.assert_called_once_with(2, discovery.cv2.CAP_AVFOUNDATION)
            video_capture.return_value.set.assert_any_call(discovery.cv2.CAP_PROP_FRAME_WIDTH, 1280)
            video_capture.return_value.set.assert_any_call(discovery.cv2.CAP_PROP_FRAME_HEIGHT, 720)


if __name__ == "__main__":
    unittest.main()
