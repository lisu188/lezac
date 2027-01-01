"""Check startup window acquisition without relaxing live keyboard assertions."""
import subprocess
import sys
import unittest
from unittest.mock import Mock, call

from test_bios_menu_input_xdotool import acquire_window
from test_buffered_menu_repeat_xdotool import acquire_window as acquire_buffered_window
from test_main_menu_xdotool import window_geometry


class WindowTests(unittest.TestCase):
    acquire = staticmethod(acquire_window)

    def probe(self, failure=None, search="2097154", operation="windowfocus"):
        calls = []

        def xdo(*args):
            calls.append(args)
            if failure and args[0] == operation:
                raise failure
            return {"search": search, "windowfocus": "", "getwindowgeometry": "X=0\nY=0\nWIDTH=960\nHEIGHT=600"}[args[0]]

        return calls, xdo

    def test_owned_visible_window(self):
        calls, xdo = self.probe()
        window, geometry = self.acquire(123, xdo)
        self.assertEqual(window, "2097154")
        self.assertEqual(geometry, {"X": "0", "Y": "0", "WIDTH": "960", "HEIGHT": "600"})
        self.assertEqual(calls, [("search", "--all", "--onlyvisible", "--pid", "123", "--name", "Larax"),
                                 ("windowfocus", "--sync", "2097154"),
                                 ("getwindowgeometry", "--shell", "2097154")])

    def test_no_window(self):
        calls, xdo = self.probe(search="")
        self.assertIsNone(self.acquire(123, xdo))
        self.assertEqual(len(calls), 1)

    def test_search_no_match(self):
        _, xdo = self.probe(subprocess.CalledProcessError(1, ["xdotool", "search"]), operation="search")
        self.assertIsNone(self.acquire(123, xdo))

    def test_focus_bad_window(self):
        _, xdo = self.probe(subprocess.CalledProcessError(1, ["xdotool", "windowfocus"], stderr="BadWindow"))
        self.assertIsNone(self.acquire(123, xdo))

    def test_geometry_bad_window(self):
        _, xdo = self.probe(subprocess.CalledProcessError(1, ["xdotool", "getwindowgeometry"], stderr="BadWindow"),
                            operation="getwindowgeometry")
        self.assertIsNone(self.acquire(123, xdo))

    def test_rediscovery_uses_new_owned_window(self):
        _, stale = self.probe(subprocess.CalledProcessError(1, ["xdotool", "windowfocus"], stderr="BadWindow"))
        self.assertIsNone(self.acquire(123, stale))
        calls, fresh = self.probe(search="4194306")
        self.assertEqual(self.acquire(123, fresh)[0], "4194306")
        self.assertEqual(calls[0][4], "123")
        self.assertEqual(calls[1][-1], "4194306")

    def test_focus_failure_after_unmap(self):
        lost = subprocess.CalledProcessError(1, ["xdotool", "windowfocus", "--sync", "2097199"])
        for empty in ("", subprocess.CalledProcessError(1, ["xdotool", "search"])):
            with self.subTest(empty=empty):
                xdo = Mock(side_effect=["2097199", lost, empty])
                self.assertIsNone(self.acquire(123, xdo))
                self.assertEqual(xdo.call_args_list[0], xdo.call_args_list[-1])

    def test_focus_failure_on_still_visible_window(self):
        lost = subprocess.CalledProcessError(1, ["xdotool", "windowfocus", "--sync", "2097199"])
        xdo = Mock(side_effect=["2097199", lost, "2097199\n4194306"])
        with self.assertRaises(subprocess.CalledProcessError) as caught:
            self.acquire(123, xdo)
        self.assertIs(caught.exception, lost)

    def test_other_focus_error_fails(self):
        _, xdo = self.probe(subprocess.CalledProcessError(1, ["xdotool", "windowfocus"], stderr="BadMatch"))
        with self.assertRaises(subprocess.CalledProcessError):
            self.acquire(123, xdo)

    def test_other_search_error_fails(self):
        _, xdo = self.probe(subprocess.CalledProcessError(2, ["xdotool", "search"]), operation="search")
        with self.assertRaises(subprocess.CalledProcessError):
            self.acquire(123, xdo)

    def test_timeout_fails(self):
        _, xdo = self.probe(subprocess.TimeoutExpired(["xdotool", "windowfocus"], 5))
        with self.assertRaises(subprocess.TimeoutExpired):
            self.acquire(123, xdo)

    def test_missing_tool_fails(self):
        _, xdo = self.probe(FileNotFoundError("xdotool"), operation="search")
        with self.assertRaises(FileNotFoundError):
            self.acquire(123, xdo)


class BufferedWindowTests(WindowTests):
    acquire = staticmethod(acquire_buffered_window)


class MainMenuWindowTests(unittest.TestCase):
    def test_focus_retries_only_after_the_owned_window_changes(self):
        child = Mock(pid=123)
        child.poll.return_value = None
        lost = subprocess.CalledProcessError(1, ["xdotool", "windowfocus", "--sync", "2097199"])
        xdo = Mock(side_effect=["2097199", lost, "4194306", "4194306", "", "X=0\nY=0\nWIDTH=960\nHEIGHT=600"])
        self.assertEqual(window_geometry(child, xdo), {"X": "0", "Y": "0", "WIDTH": "960", "HEIGHT": "600"})
        search = call("search", "--all", "--onlyvisible", "--pid", "123", "--name", "Larax")
        self.assertEqual(xdo.call_args_list, [
            search, call("windowfocus", "--sync", "2097199"), search,
            search, call("windowfocus", "--sync", "4194306"), call("getwindowgeometry", "--shell", "4194306"),
        ])

    def test_geometry_retries_with_same_child(self):
        child = Mock(pid=123)
        child.poll.return_value = None
        stale = subprocess.CalledProcessError(1, ["xdotool", "getwindowgeometry"], stderr="BadWindow")
        xdo = Mock(side_effect=["2097199", "", stale, "4194306", "", "X=0\nY=0\nWIDTH=960\nHEIGHT=600"])
        self.assertEqual(window_geometry(child, xdo), {"X": "0", "Y": "0", "WIDTH": "960", "HEIGHT": "600"})
        search = call("search", "--all", "--onlyvisible", "--pid", "123", "--name", "Larax")
        self.assertEqual(xdo.call_args_list, [
            search, call("windowfocus", "--sync", "2097199"), call("getwindowgeometry", "--shell", "2097199"),
            search, call("windowfocus", "--sync", "4194306"), call("getwindowgeometry", "--shell", "4194306"),
        ])


if __name__ == "__main__":
    result = unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]))
    if not result.wasSuccessful():
        raise SystemExit(1)
    print(f"bios_menu_window_contract=ok cases={result.testsRun} ownership=pid visible=1 stale_focus=1 no_game_restart=1")
