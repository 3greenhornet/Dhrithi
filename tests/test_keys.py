"""The keys of the online models: in Dhriti's own folder, and never in a daily copy."""
import tempfile
import unittest
import zipfile
from pathlib import Path

from dhriti import daily_copy, focus
from dhriti.constants import DEFAULT_HOME


class TestKeys(unittest.TestCase):
    def test_own_folder(self):
        self.assertEqual(Path(focus.DEFAULT_ENV_FILE), DEFAULT_HOME / ".env")

    def test_not_in_the_daily_copy(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, ".env").write_text("GROQ_API_KEY=made-up-key")
            Path(d, "focus.json").write_text("{}")
            daily_copy.ensure(d)
            made = daily_copy.copies(d)
            self.assertTrue(made)
            for z in made:
                names = zipfile.ZipFile(z).namelist()
                self.assertIn("focus.json", names)
                self.assertNotIn(".env", names)


class TestSwitchesAreWrittenDown(unittest.TestCase):
    def test_every_way_back_exists(self):
        """docs/SWITCHES.md names real switches, and the popup has the button it promises."""
        from dhriti.tester import FEATURE_IDS
        root = Path(__file__).resolve().parents[1]
        doc = (root / "docs" / "reference" / "SWITCHES.md").read_text(encoding="utf-8")
        for f in ("mark_only", "full_record", "record_private", "record_history", "chat_record", "trail_links"):
            self.assertIn(f, FEATURE_IDS)
            self.assertIn(f"`{f}`", doc)
        self.assertIn("Turn blocking on", (root / "extension" / "popup.js").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
