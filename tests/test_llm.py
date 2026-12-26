"""Tests for the unified Groq-only LLM switchboard (dhriti/llm.py)."""
import io
import json
import sys
import urllib.error
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from test_plumbing import DhritiTestCase

from dhriti import llm
from dhriti.caching import AnswerCache, Requests
from dhriti.focus import _llm_model, llm_status


class _FakeResp:
    def __init__(self, body: dict, headers: dict = None):
        self._raw = json.dumps(body).encode("utf-8")
        self.headers = headers or {}

    def read(self):
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class TestLlmSwitchboard(DhritiTestCase):
    def setUp(self):
        super().setUp()
        self.env = self.home / ".env"
        self.env.write_text("GROQ_API_KEY=test-key\nOPENAI_API_KEY=should-never-be-used\n", encoding="utf-8")
        llm._cooldown.clear()
        llm.LEFT.clear()

    def test_groq_only_policy_ignores_openai_only_env(self):
        only_oa = self.home / "oa.env"
        only_oa.write_text("OPENAI_API_KEY=sk-nope\nOPENROUTER_API_KEY=or-nope\n", encoding="utf-8")
        self.assertEqual(llm_status(str(only_oa)), {"available": False, "provider": None, "model": None})
        self.assertEqual(_llm_model(str(only_oa)), "none")
        res, model, _, _, cached = llm.call_json(
            env_file=str(only_oa), prompt="hi", part="goal", home=self.home,
            opener=lambda req, t: self.fail("must not call non-Groq provider"),
        )
        self.assertIsNone(res)
        self.assertEqual((model, cached), ("none", False))

    def test_rotates_on_429_and_records_headers_and_diary(self):
        calls = []

        def fake_open(req, timeout):
            body = json.loads(req.data.decode("utf-8"))
            calls.append(body["model"])
            if len(calls) == 1:
                raise urllib.error.HTTPError(req.full_url, 429, "rate limited", {"retry-after": "30"}, io.BytesIO(b""))
            return _FakeResp(
                {"choices": [{"message": {"content": '{"ok": true}'}}]},
                headers={"x-ratelimit-remaining-requests": "88", "x-ratelimit-limit-requests": "100"},
            )

        parsed, tag, chars, _, cached = llm.call_json(
            env_file=str(self.env), prompt="check this", part="safety", home=self.home,
            models=("openai/gpt-oss-20b", "openai/gpt-oss-120b"),
            cache_version="v1", cache_key="k1", opener=fake_open,
        )
        self.assertEqual(parsed, {"ok": True})
        self.assertEqual(calls, ["openai/gpt-oss-20b", "openai/gpt-oss-120b"])
        self.assertEqual(tag, "groq:openai/gpt-oss-120b")
        self.assertFalse(cached)
        self.assertGreater(chars, 0)
        self.assertEqual(Requests(self.home).left_of("openai/gpt-oss-120b")[:2], (88, 100))

        # Second call hits disk AnswerCache without hitting network
        parsed2, _, _, _, cached2 = llm.call_json(
            env_file=str(self.env), prompt="check this", part="safety", home=self.home,
            models=("openai/gpt-oss-120b",), cache_version="v1", cache_key="k1",
            opener=lambda req, t: self.fail("should serve from cache"),
        )
        self.assertEqual(parsed2, {"ok": True})
        self.assertTrue(cached2)
        self.assertIsNotNone(AnswerCache(self.home).get("safety", "v1", "groq:openai/gpt-oss-120b", "k1"))
