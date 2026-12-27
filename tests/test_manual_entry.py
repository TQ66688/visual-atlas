"""The manual guide remains discoverable without the optional drawing packages."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ManualEntryTests(unittest.TestCase):
    def test_find_guide(self):
        result = subprocess.check_output(
            [sys.executable, "-B", "-S", ROOT / "scripts/find.py", "手工设计", "--json"],
            encoding="utf-8")
        item, = json.loads(result)
        self.assertEqual(item["mode"], "manual")
        self.assertTrue((ROOT/item["guide"]).is_file())
        help_text = subprocess.check_output(
            [sys.executable, "-B", "-S", ROOT/item["script"], "--help"], encoding="utf-8")
        self.assertIn("--project", help_text)
