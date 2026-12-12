import unittest
from collections import Counter
from pathlib import Path

from src.counter import TokenizerCounter
from src.registry import (
    MODELS,
    TOKENIZERS,
    canonical_tokenizer_id,
    canonical_tokenizers,
    featured_models,
)


FIXTURES = (
    "Hello, world!",
    "你好，世界！",
    "def add(a, b):\n    return a + b\n",
    "Prompt-ALL: 价格￥12.50 🚀\n第二行",
    "tokenizer/tokenizer.json -> 128K context",
)


class RegistryTests(unittest.TestCase):
    def test_models_and_tokenizers_are_separate(self):
        self.assertEqual(len(TOKENIZERS), 17)
        self.assertEqual(len(canonical_tokenizers()), 15)
        self.assertEqual(len(featured_models()), 15)
        self.assertEqual(
            {canonical_tokenizer_id(model.tokenizer_id) for model in MODELS},
            {spec.id for spec in canonical_tokenizers()},
        )
        self.assertEqual(canonical_tokenizer_id("mimo-v2.6"), "qwen3")
        self.assertEqual(canonical_tokenizer_id("nemotron3"), "mistral4")

    def test_remote_assets_are_pinned(self):
        for spec in TOKENIZERS.values():
            if spec.backend != "tiktoken":
                self.assertRegex(spec.revision, r"^[0-9a-f]{40}$")

    def test_each_registered_asset_is_unique(self):
        assets = {
            (spec.backend, spec.source, spec.revision, spec.filename, spec.encoding, spec.pattern)
            for spec in TOKENIZERS.values()
        }
        self.assertEqual(len(assets), len(TOKENIZERS))


class RealTokenizerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.counter = TokenizerCounter(Path(__file__).resolve().parents[1], allow_download=False)
        cls.counter.prepare()

    def test_all_tokenizers_return_positive_stable_counts(self):
        # Exact expected values are filled from the pinned tokenizer assets.
        expected = {
            "openai-o200k": (4, 4, 12, 15, 10),
            "qwen3": (4, 4, 12, 18, 11),
            "deepseek-v3.2": (4, 4, 12, 16, 11),
            "gemma4": (4, 4, 14, 17, 12),
            "glm5": (4, 4, 12, 15, 9),
            "kimi-k3": (4, 4, 12, 15, 9),
            "llama4": (4, 5, 12, 15, 10),
            "mistral4": (4, 4, 12, 21, 13),
            "hunyuan": (4, 4, 12, 18, 11),
            "mimo-v2.6": (4, 4, 12, 18, 11),
            "nemotron3": (4, 4, 12, 21, 13),
            "minimax-m2.7": (4, 3, 12, 14, 10),
            "claude_v3": (4, 7, 13, 21, 12),
            "claude_v4_7": (6, 7, 13, 25, 19),
            "claude_v4_8": (6, 6, 13, 25, 19),
            "claude_v5": (6, 6, 13, 25, 19),
            "gemini_gemma4": (4, 4, 14, 17, 12),
        }
        self.assertEqual(set(expected), set(TOKENIZERS))
        for tokenizer_id, counts in expected.items():
            actual = tuple(self.counter.count_with_tokenizer(text, tokenizer_id) for text in FIXTURES)
            self.assertTrue(all(value > 0 for value in actual))
            self.assertEqual(actual, counts)

    def test_empty_text_is_zero_for_all_tokenizers(self):
        for tokenizer_id in TOKENIZERS:
            self.assertEqual(self.counter.count_with_tokenizer("", tokenizer_id), 0)


if __name__ == "__main__":
    unittest.main()
