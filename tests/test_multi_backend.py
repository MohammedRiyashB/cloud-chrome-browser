import unittest
from unittest.mock import MagicMock, patch
import sys
import os

os_path = "/content/cloud-chrome-browser-gpu"
if os_path not in sys.path:
    sys.path.insert(0, os_path)

import virtual_gamepad
from virtual_gamepad import get_best_backend, ChromiumGamepadBackend, NativeUInputBackend

class TestMultiBackendGamepad(unittest.TestCase):
    @patch("os.path.exists")
    @patch("os.access")
    def test_fallback_selection(self, mock_access, mock_exists):
        # Force path checks to fail to trigger fallback selection
        mock_exists.return_value = False
        mock_access.return_value = False
        
        backend = get_best_backend(path="/mock/dev/uinput")
        self.assertIsNotNone(backend)
        self.assertTrue(isinstance(backend, ChromiumGamepadBackend))

    def test_input_normalization_and_clipping(self):
        # Test _number clamping function inside virtual_gamepad
        from virtual_gamepad import _number
        self.assertEqual(_number(1.5, -1.0, 1.0), 1.0)
        self.assertEqual(_number(-2.5, -1.0, 1.0), -1.0)
        self.assertEqual(_number(0.5, -1.0, 1.0), 0.5)
        self.assertEqual(_number("invalid", -1.0, 1.0), 0.0)

    def test_shim_injection_evaluation(self):
        # Mock Playwright Page
        mock_page = MagicMock()
        backend = ChromiumGamepadBackend()
        backend.set_page(mock_page)
        
        packet = {"connected": True, "axes": [0.5, -0.2, 0.0, 1.0], "buttons": [1.0] + [0.0]*16}
        backend.update(packet)
        
        # Assert that page.evaluate was called with a js command containing state variables
        self.assertTrue(mock_page.evaluate.called)
        arg = mock_page.evaluate.call_args[0][0]
        self.assertIn("window._virtualGamepadState =", arg)
        self.assertIn("0.5", arg)

if __name__ == "__main__":
    unittest.main()
