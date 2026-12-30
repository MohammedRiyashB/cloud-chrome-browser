import unittest

from scripts.release_target import parse_target_commit


class ReleaseTargetManifestTests(unittest.TestCase):
    def test_reads_exact_target_sha(self):
        target = "1336ecb7548e0a482feabe48935a109b0ab4ec31"
        manifest = (
            "Release trigger for v2027.1.10.\n"
            f"Target commit: {target}\n"
            "Original requested main commit: "
            "a53cc91ea922b4ecb8e1b62adf088126e676c19e\n"
        )
        self.assertEqual(parse_target_commit(manifest), target)

    def test_rejects_missing_target(self):
        with self.assertRaises(ValueError):
            parse_target_commit("Release trigger for v1.2.3.\n")

    def test_rejects_short_or_malformed_target(self):
        with self.assertRaises(ValueError):
            parse_target_commit("Target commit: abc123\n")

    def test_rejects_duplicate_targets(self):
        target = "1336ecb7548e0a482feabe48935a109b0ab4ec31"
        with self.assertRaises(ValueError):
            parse_target_commit(f"Target commit: {target}\nTarget commit: {target}\n")


if __name__ == "__main__":
    unittest.main()
