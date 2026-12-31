import json
import os
import tempfile
import unittest

from gpu_runtime import (
    _write_vendor_manifest,
    build_nvidia_environment,
    chromium_gpu_args,
    is_nvidia_renderer,
)


class GpuRuntimeTests(unittest.TestCase):
    def test_nvidia_egl_uses_hardware_flags_without_swiftshader(self):
        args = chromium_gpu_args({"available": True})
        self.assertIn("--use-gl=angle", args)
        self.assertNotIn("--use-angle=gl", args)
        self.assertIn("--enable-gpu", args)
        self.assertIn("--disable-vulkan", args)
        self.assertIn("--disable-software-rasterizer", args)
        self.assertFalse(any("swiftshader" in item.lower() for item in args))

    def test_missing_nvidia_opengl_hardware_fails_closed(self):
        with self.assertRaisesRegex(RuntimeError, "NVIDIA-only rendering is required"):
            chromium_gpu_args({"available": False, "reason": "EGL context failed"})

    def test_nvidia_child_environment_selects_surfaceless_egl(self):
        with tempfile.TemporaryDirectory() as directory:
            library = os.path.join(directory, "libEGL_nvidia.so.580")
            with open(library, "w", encoding="utf-8") as output:
                output.write("test")
            env = build_nvidia_environment(
                {"library": library, "vendor_file": "/tmp/nvidia.json"},
                {"LD_LIBRARY_PATH": "/usr/lib"},
            )
        self.assertEqual(env["EGL_PLATFORM"], "surfaceless")
        self.assertEqual(env["__EGL_VENDOR_LIBRARY_FILENAMES"], "/tmp/nvidia.json")
        self.assertEqual(env["LD_LIBRARY_PATH"].split(":")[0], directory)
        self.assertNotIn("LIBGL_ALWAYS_SOFTWARE", env)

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
