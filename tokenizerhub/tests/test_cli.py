import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from src.counter import TokenizerCounter
from src.registry import MODELS, TOKENIZERS


ROOT = Path(__file__).resolve().parents[1]
TEXT = "  你好，TokenizerHub!\r\nEnglish: hello, world.\n标点：！？\r末行  \r\n"


class CliTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import sys

        cls.python = sys.executable
        cls.temp = tempfile.TemporaryDirectory()
        cls.folder = Path(cls.temp.name)
        cls.source = cls.folder / "混合 prompt.txt"
        cls.source.write_bytes(TEXT.encode("utf-8"))
        cls.counter = TokenizerCounter(ROOT, allow_download=False)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def invoke(self, *args):
        return subprocess.run(
            [self.python, str(ROOT / "tokenizerhub.py"), *args],
            cwd=self.folder, capture_output=True, encoding="utf-8",
            env={**os.environ, "HF_HUB_OFFLINE": "1"}, check=False,
        )

    def test_default_all_and_single_match_existing_counter(self):
        from dataclasses import asdict

        expected = json.loads(json.dumps([asdict(self.counter.count_model(TEXT, model)) for model in MODELS]))
        self.assertTrue(all(item["status"] == "ready" for item in expected))
        for selection in ([], ["--tokenizer", "all"], ["--tokenizer", "qwen3"]):
            with self.subTest(selection=selection):
                run = self.invoke("--file", str(self.source), "--format", "json", "--offline", *selection)
                self.assertEqual(run.returncode, 0, run.stderr)
                payload = json.loads(run.stdout)
                self.assertEqual(payload["text_length"], len(TEXT))
                wanted = expected if not selection or selection[-1] == "all" else [
                    item for item in expected if item["tokenizer_id"] == "qwen3"
                ]
                self.assertEqual(payload["results"], wanted)
                # This differs from a read that silently changes CRLF/CR to LF.
                self.assertNotEqual(payload["text_length"], len(TEXT.replace("\r\n", "\n").replace("\r", "\n")))

    def test_list_without_file_or_counter_initialization(self):
        run = self.invoke("--tokenizer", "list")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual([spec["id"] for spec in json.loads(run.stdout)["tokenizers"]], list(TOKENIZERS))
        self.assertEqual(run.stderr, "")

    def test_missing_file_and_invalid_tokenizer(self):
        for args in ([], ["--tokenizer", "unknown"]):
            run = self.invoke(*args)
            self.assertEqual(run.returncode, 2)
            self.assertEqual(run.stdout, "")
            self.assertTrue(run.stderr)

    def test_file_read_errors_stay_on_stderr(self):
        invalid = self.folder / "invalid.txt"
        invalid.write_bytes(b"\xff")
        for path in (self.folder / "missing.txt", invalid):
            run = self.invoke("--file", str(path))
            self.assertEqual(run.returncode, 1)
            self.assertEqual(run.stdout, "")
            self.assertTrue(run.stderr)

    def test_empty_file(self):
        empty = self.folder / "empty.txt"
        empty.write_bytes(b"")
        run = self.invoke("--file", str(empty), "--tokenizer", "qwen3", "--offline")
        self.assertEqual(run.returncode, 0, run.stderr)
        payload = json.loads(run.stdout)
        self.assertEqual(payload["text_length"], 0)
        self.assertEqual(payload["results"][0]["token_count"], 0)


if __name__ == "__main__":
    unittest.main()
