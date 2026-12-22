"""Image check: both models must agree, and a wrong file is never used. No model is loaded here."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

try:
    import numpy as np
    from PIL import Image
except ImportError:
    np = None

from dhriti.classifier_sidecar import image_axis as ia

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipIf(np is None, "needs numpy and pillow")
class TestTwoModels(unittest.TestCase):
    def run_with(self, suspicious, second):
        """suspicious: does CLIP suspect it. second: the specialist's score, or None (file missing)."""
        t = np.zeros((len(ia.BAD) + len(ia.OK), 2))
        t[:len(ia.BAD), 0] = 1
        t[len(ia.BAD):, 1] = 1
        vec = [1.0, 0.0] if suspicious else [0.0, 1.0]
        m = {"np": np, "t": t, "iv": mock.Mock(embed=lambda ims: [np.array(vec) for _ in ims]),
             "special": None if second is None else object()}
        ia._cache.clear()
        with mock.patch.object(ia, "_models", return_value=m), mock.patch.object(ia, "_fetch", return_value=Image.new("RGB", (64, 64))), \
                mock.patch.object(ia, "_second_look", return_value=second) as look:
            r = ia.score_urls(["https://example.com/a.jpg"])
        return r["results"][0]["score"] >= r["blur_at"], look.called, r["blur_at"]

    def test_a_suspect_the_specialist_clears_is_not_blurred(self):
        self.assertEqual(self.run_with(True, 0.06)[:2], (False, True))

    def test_both_agree(self):
        self.assertTrue(self.run_with(True, 0.9)[0])

    def test_the_specialist_is_not_asked_about_ordinary_pictures(self):
        self.assertEqual(self.run_with(False, 0.9)[:2], (False, False))

    def test_without_the_second_model_the_stricter_line_applies(self):
        self.assertEqual(self.run_with(True, None)[2], ia.CLIP_ALONE_AT)


class TestFile(unittest.TestCase):
    def test_a_file_with_another_checksum_is_refused(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict("os.environ", {"DHRITI_HOME": d}):
            resp = mock.MagicMock()
            resp.__enter__.return_value.read.return_value = b"not the model"
            with mock.patch.object(ia.urllib.request, "urlopen", return_value=resp):
                self.assertIsNone(ia._specialist())
            self.assertFalse((Path(d) / "models").exists())


class TestPage(unittest.TestCase):
    def test_reused_picture_slots_lose_the_old_blur_and_image_walls_can_be_opened(self):
        blur = (ROOT / "extension" / "image_blur.js").read_text(encoding="utf-8")
        self.assertIn('removeAttribute("data-dhriti-img")', blur)
        bg = (ROOT / "extension" / "background.js").read_text(encoding="utf-8")
        self.assertIn('{ f: "image_blur", src: "model", o: msg.url }', bg)


if __name__ == "__main__":
    unittest.main()
