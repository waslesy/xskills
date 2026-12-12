import unittest
from collections import defaultdict
from pathlib import Path

from src.counter import TokenizerCounter
from src.registry import TOKENIZERS, canonical_tokenizer_id


# Fixed bare-text audit corpus. It intentionally excludes chat templates and
# special control tokens so that comparisons reflect tokenizer segmentation.
AUDIT_CORPUS = (
    "",
    "Hello, world!",
    "The quick brown fox jumps over the lazy dog.",
    "Don't stop believing — we're testing GPT-5.",
    "你好，世界！这是中文和English混排。",
    "中文标点：，。！？【】（）《》；：……",
    "日本語の文章です。東京タワーへ行きます。",
    "ひらがな カタカナ 漢字 ありがとう こんにちは",
    "😀😃😄 🧑‍💻 👩‍🚀 ❤️‍🔥 🏳️‍🌈 👍🏽",
    "👨‍👩‍👧‍👦 ZWJ\u200d sequence and skin tone 🏽",
    "def add(a, b):\n\treturn a + b  # 中文注释",
    "function greet(name) { return `你好, ${name}!`; }",
    "SELECT * FROM users WHERE id = 42 AND name IS NOT NULL;",
    "```python\nfor i in range(3):\n    print(i)\n```",
    '{"name":"Tokenizer Hub","items":[1,true,null],"nested":{"空":"值"}}',
    '[{"id":1,"text":"你好"},{"id":2,"text":"hello"}]',
    "  leading\tspaces  \n\n trailing  ",
    "line1\r\nline2\nline3\rline4",
    "\t\t\n\n    ",
    "NFC: café / NFD: cafe\u0301 / Ångström A\u030A",
    "全角：ＡＢＣ１２３　半角 ABC123",
    "zero\u200bwidth\u00a0space\u2028line…",
    "math: ∑ᵢ₌₁ⁿ i² ≥ ½πr²; arrows → ← ⇒",
    "currency: $100 €99 £88 ¥77 ￥66 ₹55 ₩44",
    "URL https://example.com/a?x=1&y=你好#section and email a+b@example.com",
    "CJK/English混排: foo_bar-v2.7 + 3.14159 = 42%",
    "path C:\\Users\\测试\\file.txt /var/log/app.json",
    'XML <tag attr="值">text &amp; more</tag>',
    "hashes #hashtag @user _underscore --dash ... !!! ???",
    "Привет мир; مرحبا بالعالم; 안녕하세요 세계",
    "𠮷野家 𠀀 𝄞 𝕬 𝟘",
    "microsecond: 2026-09-27T09:42:31.123456+08:00",
    "repeated repeated repeated repeated 中文中文中文",
)


def behavior_signatures(counter: TokenizerCounter) -> dict[str, tuple[tuple[bytes, ...], ...]]:
    return {
        tokenizer_id: tuple(
            counter.token_byte_pieces(text, tokenizer_id) for text in AUDIT_CORPUS
        )
        for tokenizer_id, spec in TOKENIZERS.items() if spec.count_type == "exact"
    }


def exact_behavior_groups(signatures: dict[str, tuple[tuple[bytes, ...], ...]]) -> list[tuple[str, ...]]:
    groups: dict[tuple[tuple[bytes, ...], ...], list[str]] = defaultdict(list)
    for tokenizer_id, signature in signatures.items():
        groups[signature].append(tokenizer_id)
    return [tuple(sorted(ids)) for ids in groups.values() if len(ids) > 1]


def equal_corpus_rows(
    left: tuple[tuple[bytes, ...], ...], right: tuple[tuple[bytes, ...], ...]
) -> int:
    return sum(a == b for a, b in zip(left, right))


class TokenizerBehaviorAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.counter = TokenizerCounter(Path(__file__).resolve().parents[1], allow_download=False)
        cls.counter.prepare()
        cls.signatures = behavior_signatures(cls.counter)

    def test_corpus_covers_required_behavior_classes(self):
        joined = "\n".join(AUDIT_CORPUS)
        for sample in ("你好", "日本語", "😀", "def ", "{\"", "\t", "\n", "café", "\u200b"):
            self.assertIn(sample, joined)

    def test_signatures_compare_byte_pieces_not_only_counts(self):
        for signature in self.signatures.values():
            for pieces in signature:
                self.assertTrue(all(isinstance(piece, bytes) for piece in pieces))

    def test_known_exact_behavior_duplicates_are_canonicalized(self):
        self.assertEqual(
            exact_behavior_groups(self.signatures),
            [("mimo-v2.6", "qwen3"), ("mistral4", "nemotron3")],
        )
        for group in exact_behavior_groups(self.signatures):
            self.assertEqual(
                len({canonical_tokenizer_id(tokenizer_id) for tokenizer_id in group}),
                1,
            )

    def test_no_exact_duplicate_can_create_a_new_visible_family(self):
        for group in exact_behavior_groups(self.signatures):
            canonical_ids = {canonical_tokenizer_id(tokenizer_id) for tokenizer_id in group}
            self.assertEqual(len(canonical_ids), 1, group)

    def test_high_similarity_is_reported_but_not_merged(self):
        self.assertEqual(
            equal_corpus_rows(self.signatures["qwen3"], self.signatures["hunyuan"]),
            24,
        )
        self.assertNotEqual(canonical_tokenizer_id("hunyuan"), canonical_tokenizer_id("qwen3"))

    def test_minimax_is_behaviorally_independent(self):
        minimax = self.signatures["minimax-m2.7"]
        for tokenizer_id, signature in self.signatures.items():
            if tokenizer_id == "minimax-m2.7":
                continue
            self.assertLess(equal_corpus_rows(minimax, signature), len(AUDIT_CORPUS) - 2)


if __name__ == "__main__":
    unittest.main()
