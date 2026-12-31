import inspect
import unittest
from unittest.mock import patch

from virtual_gamepad import get_best_backend, _number


class TestGamepadBackendSelection(unittest.TestCase):
    def test_missing_uinput_selects_playwright_owned_browser_shim(self):
        with patch("virtual_gamepad.os.stat", side_effect=FileNotFoundError):
            backend = get_best_backend(path="/mock/dev/uinput")
        self.assertIsNone(backend)

    def test_non_character_uinput_path_is_rejected(self):
        class FakeStat:
            st_mode = 0o100600  # regular file, not a character device

        with patch("virtual_gamepad.os.stat", return_value=FakeStat()):
            backend = get_best_backend(path="/mock/dev/uinput")
        self.assertIsNone(backend)

    def test_numeric_values_are_bounded_and_finite(self):
        self.assertEqual(_number(1.5, -1.0, 1.0), 1.0)
        self.assertEqual(_number(-2.5, -1.0, 1.0), -1.0)
        self.assertEqual(_number(0.5, -1.0, 1.0), 0.5)
        self.assertEqual(_number("invalid", -1.0, 1.0), 0.0)
        self.assertEqual(_number(float("nan"), -1.0, 1.0), 0.0)
        self.assertEqual(_number(float("inf"), -1.0, 1.0), 0.0)
        self.assertEqual(_number(-float("inf"), -1.0, 1.0), 0.0)

    def test_factory_never_fabricates_uinput_character_nodes(self):
        source = inspect.getsource(get_best_backend)
        self.assertNotIn("os.mknod(", source)
        self.assertNotIn("os.makedirs", source)


if __name__ == "__main__":
    unittest.main()
