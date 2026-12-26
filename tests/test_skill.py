"""Offline regression tests for the Visual Atlas command-line tools."""
import base64
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PLATES = ROOT / "assets" / "plates"


class SkillTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)

    def cli(self, tool, *args, error=False):
        result = subprocess.run(
            [sys.executable, "-X", "utf8", ROOT / "scripts" / (tool + ".py"), *args],
            cwd=self.work, capture_output=True, encoding="utf-8",
        )
        self.assertEqual(result.returncode, 2 if error else 0, result.stderr)
        return result.stdout

    def test_catalog_and_illustrations(self):
        rows = json.loads(self.cli("find", "--json"))
        ids = {row["id"] for row in rows}
        self.assertEqual(len(rows), 146)
        self.assertEqual(len(ids), 146)
        self.assertEqual(ids, {path.stem for path in PLATES.glob("*.webp")})
        for row in rows:
            self.assertFalse({"url", "loc"} & row.keys(), row["id"])
            image = (PLATES / (row["id"] + ".webp")).read_bytes()
            self.assertEqual(image[:4] + image[8:12], b"RIFFWEBP", row["id"])

    def test_search(self):
        def ids(*args):
            return [d["id"] for d in json.loads(self.cli("find", *args, "--json"))]

        self.assertEqual(ids("梦核", "Dreamcore"), ["V10-05"])
        self.assertEqual(ids("梦核", "Poolcore"), [])
        self.assertCountEqual(ids("梦核|池核"), ["V10-05", "V10-07"])
        self.assertEqual(ids("泳池核", "--limit", "1"), ["V10-07"])
        self.assertEqual(len(ids("-e", "v10", "--limit", "3")), 3)
        self.assertEqual(ids("梦核", "-e", "V12"), [])
        for args in [("--limit", "0"), ("-e", "V99"), ("梦核|",)]:
            self.cli("find", *args, error=True)

    def test_offline_board(self):
        brief = "夜雨 </script><em>海报</em>"
        refs = ["V10-05", "V04-07", "V06-08", "I01-02", "I02-12", "V01-01"]

        def board(path, chosen, error=False):
            args = ["--brief", brief, "--out", path]
            for ref in chosen:
                args.extend(["--option", ref, "留出天空", "突出轮廓"])
            self.cli("board", *args, error=error)

        for count in range(2, 6):
            path = self.work / f"方案{count}.html"
            board(path, refs[:count])
            page = path.read_text(encoding="utf-8")
            self.assertNotIn(brief, page)
            block = re.search(r'<script[^>]*id="choice-data"[^>]*>(.*?)</script>', page, re.S)
            self.assertIsNotNone(block)
            data = json.loads(block.group(1))
            self.assertEqual(data["brief"], brief)
            options = data["options"]
            self.assertEqual([o["id"] for o in options], refs[:count])
            self.assertEqual([o["key"] for o in options], list("ABCDE"[:count]))
            for option in options:
                prefix, encoded = option["img"].split(",", 1)
                self.assertEqual(prefix, "data:image/webp;base64")
                source = PLATES / (option["id"] + ".webp")
                self.assertEqual(base64.b64decode(encoded, validate=True), source.read_bytes())

        board(path, refs[:2], error=True)
        self.assertEqual(path.read_text(encoding="utf-8"), page)
        for invalid in [refs[:1], refs, ["V10-05", "v10-05"], ["V10-05", "V99-01"]]:
            target = self.work / "invalid.html"
            board(target, invalid, error=True)
            self.assertFalse(target.exists())

    def test_timing(self):
        for number in range(1, 16):
            with self.subTest(group=number):
                out = self.cli("timing", f"V{number:02}", "--fps", "24", "--seconds", "18", "--reveal")
                spans = re.findall(r"\[\s*(\d+),\s*(\d+)\)", out)
                self.assertEqual(len(spans), 11 if number in (7, 8) else 9)
                cursor = 0
                for start, end in spans:
                    self.assertEqual(int(start), cursor)
                    self.assertGreater(int(end), cursor)
                    cursor = int(end)
                self.assertEqual(cursor, 432)
        for args in [("I01",), ("I02",), ("V01", "--fps", "0"), ("V01", "--seconds", "0.01")]:
            self.cli("timing", *args, error=True)


if __name__ == "__main__":
    unittest.main()
