"""The sound that survives the page (extension/offscreen_audio.html).

The reviews found it true and said so: the ambient noise died with the timer
page and the bell needed a page to be open. The repair keeps the whole chain in
the extension's hands and holds it to its laws, pinned here the way the extension
is always pinned — the surfaces and the wiring, because a browser cannot run in
this test:

- the offscreen document owns the playing; the timer page only asks (through the
  relay), and the page plays itself only when the extension does not answer;
- one door and one law: every command passes the worker, the mute is decided
  there, and the worker itself rings when the timer ends (an alarm, so no page
  has to stay open for it);
- an exam is quiet: STOP_ALL clears the bell alarm and stops the noise;
- the extension's copy of the synth is the dashboard's own file, kept identical
  by a test, because two synths that drift are two different bells.
"""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(*parts):
    return ROOT.joinpath(*parts).read_text(encoding="utf-8", errors="replace")


class OneSynth(unittest.TestCase):
    def test_the_extension_copy_is_the_dashboards_own_file(self):
        a = read("dashboard", "audio_synth.js")
        b = read("extension", "audio_synth.js")
        self.assertEqual(a, b, "the two synths drifted apart: the same bell must sound the same")


class TheOffscreenDocument(unittest.TestCase):
    def setUp(self):
        self.html = read("extension", "offscreen_audio.html")
        self.js = read("extension", "offscreen_audio.js")

    def test_it_loads_the_synths_it_owns(self):
        self.assertIn("audio_synth.js", self.html)
        self.assertIn("offscreen_audio.js", self.html)

    def test_it_plays_only_what_the_worker_sends(self):
        self.assertIn('"DH_AUDIO_PLAY"', self.js)
        self.assertIn('msg.cmd === "noise"', self.js)
        self.assertIn('msg.cmd === "stop"', self.js)
        self.assertIn('msg.cmd === "bell"', self.js)
        self.assertIn('msg.cmd === "vol"', self.js)
        self.assertIn("chrome.runtime.onMessage", self.js)

    def test_no_other_message_wakes_it(self):
        self.assertNotIn("TESTER_SYNC_NOW", self.js)
        self.assertNotIn("fetch(", self.js)


class TheWorkerKeepsOneDoor(unittest.TestCase):
    def setUp(self):
        self.bg = read("extension", "background.js")

    def test_the_offscreen_document_is_created_for_audio(self):
        self.assertIn("chrome.offscreen.createDocument", self.bg)
        self.assertIn('"AUDIO_PLAYBACK"', self.bg)
        self.assertIn("offscreen_audio.html", self.bg)

    def test_failed_offscreen_message_allows_a_later_reconnect(self):
        self.assertIn("audioDocumentReady = null", self.bg)
        self.assertIn("no audio reply", self.bg)

    def test_failed_document_creation_does_not_poison_future_attempts(self):
        self.assertIn("if (!ready)", self.bg)
        self.assertIn("transient createDocument failure", self.bg)

    def test_every_command_passes_the_worker_and_the_mute_is_decided_there(self):
        for needle in ('msg.type === "DH_AUDIO"', 'msg.type === "DH_AUDIO_MUTE"',
                       'msg.type === "DH_AUDIO_STATE"'):
            self.assertIn(needle, self.bg)
        self.assertIn("audioMuted()", self.bg)
        self.assertIn('cmd !== "stop" && await audioMuted()', self.bg)   # stop is never muted away

    def test_the_worker_rings_when_the_timer_ends_and_only_once(self):
        self.assertIn('"dhriti_audio_bell"', self.bg)
        self.assertIn("chrome.alarms.create(\"dhriti_audio_bell\"", self.bg)
        self.assertIn('why === "end"', self.bg)                 # the debounce holds only end-bells
        self.assertIn("A test ring", self.bg)                  # the comment names the promise

    def test_a_page_noise_that_starts_a_timer_sets_the_bell_alarm(self):
        self.assertIn("if (msg.end) chrome.alarms.create", self.bg)

    def test_an_exam_is_quiet(self):
        # inside STOP_ALL: the bell alarm and the noise go with the daemon
        self.assertIn('chrome.alarms.clear("dhriti_audio_bell")', self.bg)
        self.assertIn('await audioPlay("stop")', self.bg)

    def test_the_mute_silences_what_is_playing_too(self):
        self.assertIn("if (msg.on) { lastEndBell = 0; await audioPlay(\"stop\"); }", self.bg)


class TheRelays(unittest.TestCase):
    def test_the_dashboard_relay_carries_sound_commands_and_replies(self):
        relay = read("extension", "tester_relay.js")
        self.assertIn("dhriti-audio", relay)
        self.assertIn('"DH_AUDIO"', relay)
        self.assertIn("dhriti-audio-reply", relay)

    def test_the_page_asks_the_extension_first_and_keeps_the_old_way(self):
        send = read("dashboard", "audio_send.js")
        self.assertIn("window.DhritiSound", send)
        self.assertIn("dhriti-audio", send)
        self.assertIn("/audio_synth.js", send)        # the fallback is the page itself, as before
        self.assertIn("setTimeout", send)              # no answer in a moment means no extension


class ThePagesSayWhatIsTrue(unittest.TestCase):
    def test_the_timer_page_asks_instead_of_playing_directly(self):
        html = read("dashboard", "timer.html")
        self.assertIn("/audio_send.js", html)
        self.assertNotIn('src="/audio_synth.js"', html)
        js = read("dashboard", "timer.js")
        self.assertIn("DhritiSound", js)
        self.assertNotIn("DhritiAudio", js)

    def test_the_honest_note_tells_both_truths(self):
        html = read("dashboard", "timer.html")
        self.assertIn("With the browser extension the sound runs on too", html)
        self.assertIn("without it, the sound stops when you leave this page", html)

    def test_the_menu_ring_goes_through_the_same_door_and_is_named_an_end_bell(self):
        nav = read("dashboard", "nav.js")
        self.assertIn("DhritiSound", nav)
        self.assertIn('"/audio_send.js"', nav)
        self.assertNotIn("DhritiAudio", nav)

    def test_the_timer_passes_its_end_so_the_worker_can_ring(self):
        js = read("dashboard", "timer.js")
        self.assertIn("S().noise(noise, $(\"vol\").value / 100, next.end)", js)

    def test_a_chosen_bell_is_tested_as_a_test_ring(self):
        js = read("dashboard", "timer.js")
        self.assertIn('S().bell(k, "test")', js)

    def test_ambient_noise_uses_the_same_extension_relay(self):
        js = read("dashboard", "timer.js")
        self.assertIn('S().noise(k, $("vol").value / 100, get().end || 0)', js)
        self.assertNotIn("A()", js)


class ThePillKeepsTheMute(unittest.TestCase):
    def setUp(self):
        self.pill = read("extension", "focus_bar.js")

    def test_the_sound_switch_stands_beside_the_time_it_owns(self):
        self.assertIn('class="snd"', self.pill)
        self.assertIn(".tmr", self.pill)

    def test_one_press_mutes_and_the_state_is_the_extensions_own(self):
        self.assertIn('"DH_AUDIO_MUTE"', self.pill)
        self.assertIn('"DH_AUDIO_STATE"', self.pill)

    def test_pressing_the_sound_never_opens_the_pill(self):
        self.assertIn('e.target.closest(".snd")', self.pill)
        self.assertIn("stopPropagation", self.pill)

    def test_the_switch_is_hidden_when_no_timer_runs(self):
        self.assertIn("b.hidden = !fmtTimer(timerState)", self.pill)


class TheManifestLetsIt(unittest.TestCase):
    def test_offscreen_is_permitted(self):
        m = json.loads(read("extension", "manifest.json"))
        self.assertIn("offscreen", m["permissions"])


if __name__ == "__main__":
    unittest.main()
