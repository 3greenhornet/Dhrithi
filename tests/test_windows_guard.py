"""Dhriti Guard: the policy layer that blocks with the extension off.
Runs the real script against a scratch registry key and temp folders (no admin)."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "integrations" / "windows" / "dhriti-guard.ps1"


@unittest.skipUnless(sys.platform == "win32" and shutil.which("powershell"), "Windows only")
class TestWindowsGuard(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.home, self.dir = self.tmp / "home", self.tmp / "guard"
        self.home.mkdir(); self.dir.mkdir()
        self.sub = rf"SOFTWARE\DhritiGuardTest\{uuid.uuid4().hex}"
        (self.dir / "config.json").write_text(json.dumps({"home": str(self.home)}), encoding="utf-8")
        self.sites("example.com", "https://www.example.org/page")
        self.levels()

    def tearDown(self):
        subprocess.run(["reg", "delete", "HKCU\\" + self.sub, "/f"], capture_output=True)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def sites(self, *names, home=None):
        body = "[sites]\n" + "\n".join(names) + "\nnodot  # x\n[words]\nword.example\n"
        ((home or self.home) / "blocklist.txt").write_text(body, encoding="utf-8")

    def levels(self, home=None, **kw):
        ((home or self.home) / "tester.json").write_text(json.dumps({"master": "paused", "features": kw}), encoding="utf-8")

    def run_guard(self, *extra):
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT),
                            "-Dir", str(self.dir), "-RegBase", "HKCU:\\" + self.sub, *extra],
                           capture_output=True, text=True, timeout=90)
        self.assertEqual(r.returncode, 0, r.stderr)
        return self.rules()

    def key(self, browser="BraveSoftware\\Brave"):
        return self.sub + "\\" + browser + "\\URLBlocklist"

    def rules(self, browser="BraveSoftware\\Brave"):
        import winreg
        out, i = {}, 0
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.key(browser)) as k:
                while True:
                    try:
                        n, v, _ = winreg.EnumValue(k, i)
                    except OSError:
                        break
                    out[int(n)] = v; i += 1
        except OSError:
            return []
        self.assertEqual(sorted(out), list(range(1, len(out) + 1)))   # browsers need 1..n
        return [out[n] for n in sorted(out)]

    def test_applies_both_blocks_even_when_paused(self):
        r = self.run_guard()
        for want in ("example.com", "example.org", "google.com/search?udm=2"):
            self.assertIn(want, r)
        self.assertNotIn("word.example", r)
        self.assertNotIn("nodot", r)
        for b in ("Google\\Chrome", "Microsoft\\Edge", "Chromium"):
            self.assertEqual(self.rules(b), r)

    def test_switches_are_separate_and_unreadable_file_keeps_the_last(self):
        self.levels(block_list="off")
        r = self.run_guard()
        self.assertNotIn("example.com", r)
        self.assertIn("images.google.com", r)
        self.levels(image_search_block="off")
        r = self.run_guard()
        self.assertEqual(sorted(r), ["example.com", "example.org"])
        (self.home / "tester.json").write_text("{broken", encoding="utf-8")
        self.assertEqual(self.run_guard(), r)
        (self.home / "tester.json").unlink()
        self.assertEqual(self.run_guard(), r)

    def test_removed_site_waits_24_hours(self):
        self.run_guard()
        self.sites("example.org")
        self.assertIn("example.com", self.run_guard())
        (self.home / "blocklist.txt").unlink()
        self.assertIn("example.org", self.run_guard())
        p = self.dir / "state.json"
        st = json.loads(p.read_text(encoding="utf-8"))
        st["sites"]["example.com"] -= 25 * 3600
        p.write_text(json.dumps(st), encoding="utf-8")
        r = self.run_guard()
        self.assertNotIn("example.com", r)
        self.assertIn("example.org", r)

    def test_time_sinks_change_at_once(self):
        f = self.home / "blocklist.txt"
        f.write_text("[sites]\nexample.com\n[distraction_sites]\nexample.net\nexample.edu\n", encoding="utf-8")
        r = self.run_guard()
        self.assertIn("example.net", r); self.assertIn("example.edu", r)
        f.write_text("[sites]\nexample.com\n[timed_sites]\nexample.net\n", encoding="utf-8")
        r = self.run_guard()
        self.assertNotIn("example.net", r); self.assertNotIn("example.edu", r)
        f.write_text("[timed_sites]\nexample.com\n", encoding="utf-8")    # explicit: moving it is not a way out
        self.assertIn("example.com", self.run_guard())

    def test_upgrade_frees_sites_already_moved_to_timed(self):
        self.levels(image_search_block="off")
        (self.dir / "state.json").write_text(json.dumps({"live": True, "list_on": True, "images_on": True, "owned": [],
            "sites": {"example.com": 0, "example.net": 1797923000, "example.edu": 9999999999}}), encoding="utf-8")
        (self.home / "blocklist.txt").write_text("[sites]\nexample.com\n[timed_sites]\nexample.net\n", encoding="utf-8")
        self.assertEqual(self.run_guard(), ["example.com", "example.edu"])

    def test_other_policies_survive_and_clear_removes_ours(self):
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, self.key()) as k:
            winreg.SetValueEx(k, "1", 0, winreg.REG_SZ, "someone-else.test")
        self.assertIn("someone-else.test", self.run_guard())
        self.assertEqual(self.run_guard("-Clear"), ["someone-else.test"])
        self.assertEqual(self.rules("Google\\Chrome"), [])

    def test_trial_folder_only_works_before_going_live(self):
        trial = self.home / "guard_test"
        trial.mkdir()
        self.sites("example.net", home=trial); self.levels(home=trial)
        r = self.run_guard()
        self.assertIn("example.net", r); self.assertNotIn("example.com", r)
        shutil.rmtree(trial)
        r = self.run_guard()
        self.assertIn("example.com", r); self.assertNotIn("example.net", r)
        trial.mkdir()
        self.sites("example.net", home=trial); self.levels(home=trial, block_list="off")
        self.assertIn("example.com", self.run_guard())

    def test_status_holds_numbers_only(self):
        self.run_guard()
        text = (self.dir / "status.json").read_text(encoding="utf-8")
        self.assertNotIn("example", text)
        self.assertEqual(json.loads(text)["sites"], 2)


if __name__ == "__main__":
    unittest.main()
