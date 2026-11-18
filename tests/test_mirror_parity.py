"""
Tests that app/ and functions/app/ maintain 100% SHA-256 mirror parity.
"""
import unittest
from pathlib import Path
from scripts.sync_functions_mirror import verify_mirror


class TestMirrorParity(unittest.TestCase):
    def test_functions_app_mirror_parity(self):
        repo_root = Path(__file__).resolve().parent.parent
        src_dir = repo_root / "app"
        dst_dir = repo_root / "functions/app"
        is_parity, errors = verify_mirror(src_dir, dst_dir, include_config=True, repo_root=repo_root)
        self.assertTrue(
            is_parity,
            f"Mirror parity mismatch between app/ and functions/app/:\n" + "\n".join(errors)
        )


if __name__ == "__main__":
    unittest.main()
