import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "sanitize_fidelity", ROOT / "scripts/sanitize-fidelity-evidence.py")
sanitize_fidelity = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sanitize_fidelity)


class FidelityEvidenceSanitizerTests(unittest.TestCase):
    def test_redacts_accounts_ids_urls_and_markers_but_keeps_sha256(self):
        digest = "a" * 64
        raw = {
            "detail": "http://seafile.lab/lib/12345678-1234-1234-1234-123456789abc/file/x?access_token=secret marker=typed123",
            "account": "synthetic@example.invalid",
            "saved_sha256": digest,
            "scripts_sha256": {"fidelity_probe.py": digest},
        }
        result = sanitize_fidelity.sanitize(raw)
        self.assertNotIn("secret", result["detail"])
        self.assertNotIn("12345678-1234-1234-1234-123456789abc", result["detail"])
        self.assertNotIn("synthetic@example.invalid", result["account"])
        self.assertIn("<synthetic-marker>", result["detail"])
        self.assertEqual(result["saved_sha256"], digest)
        self.assertEqual(result["scripts_sha256"]["fidelity_probe.py"], digest)
        self.assertEqual(sanitize_fidelity.leaks(result), [])


if __name__ == "__main__":
    unittest.main()
