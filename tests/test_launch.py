"""The launcher's windows: the studio's own and the one that says why it cannot start, each an app window on the
studio's own profile, maximised (the owner's word, 8 Dec 2026: "all studios to open in maximised windows always!";
the studio's window had a fixed 1500 x 950)."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import launch  # noqa: E402


class WindowTest(unittest.TestCase):
    def test_the_studio_window_opens_maximised(self):
        started = []
        with mock.patch.object(launch.subprocess, "Popen", lambda args, **kw: started.append(args)):
            launch.open_window("C:/chrome/chrome.exe", "http://127.0.0.1:1/auth?token=t")
        [args] = started
        self.assertEqual(args[:3], ["C:/chrome/chrome.exe", "--app=http://127.0.0.1:1/auth?token=t",
                                    f"--user-data-dir={launch.PROFILE}"])
        self.assertIn("--start-maximized", args)
        self.assertFalse([a for a in args if a.startswith("--window-size")], "no size forced on it")

    def test_the_cannot_start_window_opens_maximised(self):
        started = []
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(launch, "DATA", Path(tmp)), mock.patch.object(launch, "LOG", Path(tmp) / "studio.log"), \
                mock.patch.object(launch, "log", lambda *a, **k: None), \
                mock.patch.object(launch, "find_browser", lambda override="": "C:/chrome/chrome.exe"), \
                mock.patch.object(launch.subprocess, "Popen", lambda args, **kw: started.append(args)):
            self.assertEqual(launch.fail(["Port 8790 is in use."]), 1)
        [args] = started
        self.assertIn("--start-maximized", args)
        self.assertFalse([a for a in args if a.startswith("--window-size")], "no size forced on it")


if __name__ == "__main__":
    unittest.main()
