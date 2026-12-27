"""PSD preview, placement and pixel-layer round trip."""

import io
import struct
import sys
import tempfile
import unittest
from pathlib import Path

try:
    from PIL import Image, ImageCms
except ImportError:
    Image = None
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from layered import write_psd


@unittest.skipIf(Image is None, "Requires Pillow with ImageCms")
class LayeredTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.output = Path(directory.name) / "proof.psd"
        self.base = Image.new("RGBA", (30, 24), "#263956")

    def test_layer_order_alpha_and_preview(self):
        top = Image.new("RGBA", self.base.size)
        top.paste((252, 77, 62, 128), (5, 6, 17, 16))
        edge = Image.new("RGBA", self.base.size)
        edge.paste((85, 211, 81, 255), (12, 2, 30, 10))
        layers = [("Paper", self.base), ("花与叶", top), ("Edge", edge)]
        expected = Image.alpha_composite(Image.alpha_composite(self.base, top), edge)
        expected = expected.convert("RGB")
        write_psd(self.output, layers, expected, dpi=240)

        with Image.open(self.output) as psd:
            self.assertEqual(psd.mode, "RGB")
            self.assertEqual(psd.size, expected.size)
            self.assertEqual(psd.tobytes(), expected.tobytes())
            profile = ImageCms.ImageCmsProfile(io.BytesIO(psd.info["icc_profile"]))
            self.assertIn("srgb", ImageCms.getProfileName(profile).lower())
            resolution = next(data for key, _, data in psd.resources if key == 1005)
            self.assertEqual(struct.unpack(">IHHIHH", resolution),
                             (240 << 16, 1, 1, 240 << 16, 1, 1))
            self.assertEqual([entry[2] for entry in psd.layers],
                             [(0, 0, 30, 24), (5, 6, 17, 16), (12, 2, 30, 10)])

        # Read the raw planes separately from the flattened preview.
        data = self.output.read_bytes()
        self.assertIn("花与叶".encode("utf-16-be"), data)
        pixels = [im.crop(im.getchannel("A").getbbox()) for _, im in layers]
        planes = b"".join(b"\0\0" + im.getchannel(b).tobytes()
                          for im in pixels for b in "ARGB")
        self.assertIn(planes, data)

    def test_invalid_layer_before_write(self):
        rgb = self.base.convert("RGB")
        for layers in ([], [("A", rgb)], [("B", self.base.crop((0, 0, 6, 8)))]):
            with self.assertRaises(ValueError):
                write_psd(self.output, layers, rgb)
        self.assertFalse(self.output.exists())

    def test_blank_layer(self):
        blank = Image.new("RGBA", self.base.size)
        write_psd(self.output, [("Base", self.base), ("Empty", blank)],
                  self.base.convert("RGB"))
        with Image.open(self.output) as psd:
            self.assertEqual(psd.n_frames, 2)
            self.assertEqual(psd.layers[1][2], (0, 0, 1, 1))
