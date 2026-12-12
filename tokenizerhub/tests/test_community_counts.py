import json
import unittest
from pathlib import Path

from src.counter import TokenizerCounter
from src.registry import TOKENIZERS


ROOT = Path(__file__).resolve().parents[1]
COMMUNITY = ROOT / "tests/fixtures/community"


class CommunityCountTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.counter = TokenizerCounter(ROOT, allow_download=False)

    def test_claude_recorded_body_counts(self):
        fixture = json.loads((COMMUNITY / "claude-count-tokens.json").read_text(encoding="utf-8"))
        self.assertGreater(len(fixture["cases"]), 0)
        for tokenizer_id, meta in fixture["encodings"].items():
            for row in fixture["cases"]:
                with self.subTest(tokenizer=tokenizer_id, case=row["name"]):
                    self.assertEqual(
                        self.counter.count_with_tokenizer(row["text"], tokenizer_id),
                        row["input_tokens"][tokenizer_id] - meta["frame"],
                    )

    def test_gemini_reuses_gemma_and_reproduces_55_of_56(self):
        rows = json.loads((COMMUNITY / "corpus.json").read_text(encoding="utf-8"))["samples"]
        truth = json.loads((COMMUNITY / "ground_truth_gemini.json").read_text(encoding="utf-8"))
        self.assertEqual(len(rows), 56)
        diffs = []
        for row in rows:
            actual = self.counter.count_with_tokenizer(row["text"], "gemini_gemma4")
            self.assertEqual(actual, self.counter.count_with_tokenizer(row["text"], "gemma4"))
            if actual != truth["counts"][row["name"]]:
                diffs.append((row["name"], actual, truth["counts"][row["name"]]))
        self.assertEqual(diffs, [("html", 32, 29)])
        self.assertIs(self.counter._loaded["gemini_gemma4"], self.counter._loaded["gemma4"])

    def test_approximation_scope_and_grok_is_pending(self):
        for tokenizer_id in ("claude_v3", "claude_v4_7", "claude_v4_8", "claude_v5", "gemini_gemma4"):
            spec = TOKENIZERS[tokenizer_id]
            self.assertEqual(spec.count_type, "approximate")
            self.assertTrue(spec.implementation_source)
            self.assertTrue(spec.applicable_models)
            self.assertIn("社区测试", spec.accuracy_note)
        self.assertNotIn("grok_4_7_approx", TOKENIZERS)
        self.assertNotIn("grok2_proxy", TOKENIZERS)
