"""Integration tests for offline print projects."""
import json
import subprocess
from pathlib import Path
import sys
import tempfile
import unittest

try:
    from PIL import Image, ImageFont
    import numpy
except ImportError:
    Image = None

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipIf(Image is None, "Requires Pillow and NumPy")
class ManualTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name)

    def run_print(self, folder, *args, error=False):
        out = self.base / folder
        proc = subprocess.run([sys.executable, "-B", ROOT / "scripts/manual.py",
                               "--out", out, *args], cwd=self.base,
                              capture_output=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 2 if error else 0, proc.stderr)
        return out

    def test_sample_projects(self):
        for name, count in [("rail", 10), ("flight", 9)]:
            src = ROOT / f"assets/manual/{name}.json"
            folder = self.run_print(name, "--project", src, "--width", "250",
                                    "--title", "LINE", "--subtitle", "")
            with Image.open(folder/"cover.png") as flat, Image.open(folder/"cover.psd") as psd:
                self.assertEqual(flat.size, (250,350))
                self.assertEqual(flat.tobytes(), psd.tobytes())
                self.assertEqual(psd.n_frames, count)
                self.assertEqual(psd.layers[-1][2], (0, 0, 1, 1))
            with Image.open(folder/"proof.png") as proof:
                self.assertEqual(proof.size, (312,210))
                self.assertEqual(proof.getpixel((211,71))[0], proof.getpixel((211,71))[2])

    def test_title_only_and_overwrite(self):
        first = self.run_print("first", "--title", "AIR", "--subtitle", "PRINT",
                               "--width", "240", "--png-only")
        self.assertFalse((first/"cover.psd").exists())
        spec = first/"project.json"
        before = spec.read_bytes()
        self.run_print("first", "--title", "WIND", error=True)
        self.assertEqual(before, spec.read_bytes())
        changed = self.run_print("next", "--project", spec, "--title", "WIND")
        with Image.open(first/"cover.png") as x, Image.open(changed/"cover.png") as y:
            self.assertNotEqual(x.tobytes(), y.tobytes())
            area = (65,0,240,336)
            self.assertEqual(x.crop(area).tobytes(), y.crop(area).tobytes())

    def test_relative_assets_and_portability(self):
        base = self.base / "origin"
        base.mkdir()
        Image.new("RGBA", (80,60), (244,12,45,195)).save(base/"art.png")
        cfg = {"canvas":[400,400], "paper":"#ffffff", "palette":{},
               "layers":[{"name":"plate", "type":"image","src":"art.png","grain":3,
                         "box":[10,20,320,280],"offset":[7,0]}]}
        spec = base/"sample.json"
        spec.write_text(json.dumps(cfg), encoding="utf-8")
        folder = self.run_print("a", "--project", spec, "--width", "300")
        (base/"art.png").rename(self.base/"outside.png")
        rerun = self.run_print("b", "--project", folder/"project.json")
        self.assertEqual((folder/"cover.png").read_bytes(), (rerun/"cover.png").read_bytes())
        cfg["layers"][0]["src"] = "../outside.png"
        spec.write_text(json.dumps(cfg), encoding="utf-8")
        self.assertFalse(self.run_print("bad", "--project", spec, error=True).exists())

    def test_reject_invalid_inputs(self):
        for flag, value in [("--width","0"), ("--title",""), ("--title","X\nY"),
                            ("--font","missing-font-file.ttf"), ("--width","15000")]:
            self.assertFalse(self.run_print("bad", flag, value, error=True).exists())


if __name__ == "__main__":
    unittest.main()
