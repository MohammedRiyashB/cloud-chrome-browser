import json
import os
import tempfile
import unittest

from gpu_runtime import (
    _write_vendor_manifest,
    chromium_gpu_args,
    is_nvidia_renderer,
)


class GpuRuntimeTests(unittest.TestCase):
    def test_nvidia_egl_uses_hardware_flags_without_swiftshader(self):
        args = chromium_gpu_args({"available": True})
        self.assertIn("--use-gl=egl", args)
        self.assertIn("--use-angle=gl", args)
        self.assertIn("--disable-software-rasterizer", args)
        self.assertFalse(any("swiftshader" in item.lower() for item in args))

    def test_missing_nvidia_egl_does_not_force_software_renderer(self):
        args = chromium_gpu_args({"available": False})
        self.assertEqual(args, [])
        self.assertFalse(any("swiftshader" in item.lower() for item in args))

    def test_unsafe_swiftshader_requires_explicit_opt_in(self):
        args = chromium_gpu_args({"available": False}, allow_unsafe_swiftshader=True)
        self.assertIn("--enable-unsafe-swiftshader", args)
        self.assertIn("--use-angle=swiftshader-webgl", args)

    def test_nvidia_renderer_verification_is_not_based_on_nvenc(self):
        self.assertTrue(is_nvidia_renderer("ANGLE (NVIDIA, NVIDIA T4, OpenGL 4.6)"))
        self.assertFalse(is_nvidia_renderer("ANGLE (Google, Vulkan SwiftShader)"))
        self.assertFalse(is_nvidia_renderer(""))

    def test_vendor_manifest_is_generated_with_the_real_library_name(self):
        with tempfile.TemporaryDirectory() as directory:
            path = _write_vendor_manifest("libEGL_nvidia.so.0", directory)
            self.assertTrue(os.path.isfile(path))
            with open(path, encoding="utf-8") as source:
                manifest = json.load(source)
            self.assertEqual(manifest["file_format_version"], "1.0.0")
            self.assertEqual(manifest["ICD"]["library_path"], "libEGL_nvidia.so.0")


if __name__ == "__main__":
    unittest.main()
