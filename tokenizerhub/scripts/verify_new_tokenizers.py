"""Reproduce calibration and HTTP/CLI parity without provider credentials."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import main
from src.registry import TOKENIZERS

COMMUNITY = ROOT / "tests/fixtures/community"
MATRIX = {
    "chinese_long": "中文长段落。保留空格、标点与换行，用于验证本地计数。" * 100,
    "english": "The quick brown fox jumps over the lazy dog.",
    "code": "def add(a, b):\n    return a + b  # 中文\n",
    "digits": "12345678901234567890 0.123456 1e10",
    "emoji": "😀 👨‍👩‍👧‍👦 🏳️‍🌈 👍🏽",
    "mixed": "  你好，TokenizerHub!\r\nEnglish: hello, world.\n标点：！？\r末行  \r\n",
    "CRLF": "hello\r\nworld\r\n",
    "LF": "hello\nworld\n",
    "CR": "hello\rworld\r",
    "leading_space": " hello",
    "leading_two_spaces": "  hello",
    "newline_tail": "hello\n\n\n\n\n\n\n\n",
    "empty": "",
}
def cli(args, cwd):
    run = subprocess.run([sys.executable, str(ROOT / "tokenizerhub.py"), *args],
                         cwd=cwd, capture_output=True, encoding="utf-8")
    assert run.returncode == 0, (args, run.stderr)
    assert not run.stderr, run.stderr
    return json.loads(run.stdout)

def main_verify():
    main.COUNTER.allow_download = False
    server = main.ThreadingHTTPServer(("127.0.0.1", 0), main.Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    report = {"claude": {}, "gemini": {}, "matrix": [], "cli": {}}
    try:
        fixture = json.loads((COMMUNITY / "claude-count-tokens.json").read_text(encoding="utf-8"))
        for name, meta in fixture["encodings"].items():
            errors, differences, zero = [], [], 0
            for row in fixture["cases"]:
                expected = row["input_tokens"][name] - meta["frame"]
                actual = main.COUNTER.count_with_tokenizer(row["text"], name)
                if expected > 0:
                    errors.append(abs(actual - expected) / expected * 100)
                else:
                    zero += 1
                if actual != expected:
                    differences.append({"name": row["name"], "expected": expected, "actual": actual})
            report["claude"][name] = {
                **meta, "samples": len(fixture["cases"]), "mape_samples": len(errors),
                "zero_body_samples": zero, "MAPE_percent": sum(errors) / len(errors),
                "max_APE_percent": max(errors), "differences": differences,
            }
        corpus = json.loads((COMMUNITY / "corpus.json").read_text(encoding="utf-8"))["samples"]
        truth = json.loads((COMMUNITY / "ground_truth_gemini.json").read_text(encoding="utf-8"))
        diffs = []
        for row in corpus:
            actual = main.COUNTER.count_with_tokenizer(row["text"], "gemini_gemma4")
            assert actual == main.COUNTER.count_with_tokenizer(row["text"], "gemma4")
            if actual != truth["counts"][row["name"]]:
                diffs.append({"sample": row["name"], "local": actual, "recorded": truth["counts"][row["name"]]})
        report["gemini"] = {"samples": len(corpus), "agree": len(corpus)-len(diffs),
                            "agreement_percent": (len(corpus)-len(diffs))/len(corpus)*100,
                            "reference": truth["produced_by"], "differences": diffs}
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "mixed prompt.txt"
            listing = cli(["--tokenizer", "list"], folder)
            assert [s["id"] for s in listing["tokenizers"]] == list(TOKENIZERS)
            report["cli"]["list_count"] = len(listing["tokenizers"])
            for label, text in MATRIX.items():
                source.write_bytes(text.encode("utf-8"))
                payload = cli(["--file", str(source), "--format", "json", "--offline"], folder)
                assert payload["text_length"] == len(text)
                assert len(payload["results"]) == 17
                assert all(r["status"] == "ready" for r in payload["results"])
                request = urllib.request.Request(
                    f"http://127.0.0.1:{server.server_port}/api/count",
                    data=json.dumps({"text": text}).encode("utf-8"),
                    headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(request, timeout=60) as response:
                    body = json.load(response)
                indexed = {r["tokenizer_id"]: r for r in payload["results"]}
                assert all(r == indexed[r["tokenizer_id"]] for r in body["results"])
                assert body["text_length"] == len(text)
                if label == "mixed":
                    explicit = cli(["--file", str(source), "--tokenizer", "all", "--format", "json", "--offline"], folder)
                    assert explicit == payload
                    for name in ("claude_v3", "claude_v4_7", "claude_v4_8", "claude_v5", "gemini_gemma4"):
                        single = cli(["--file", str(source), "--tokenizer", name, "--format", "json", "--offline"], folder)
                        assert single["results"] == [indexed[name]]
                    report["cli"]["mixed_text_counts"] = {k:r["token_count"] for k,r in indexed.items()}
                    report["cli"]["default_equals_all"] = True
                    report["cli"]["five_explicit_calls_match"] = True
                report["matrix"].append({"name": label, "characters": len(text),
                                          "cli_results": len(payload["results"]), "http_results": len(body["results"]),
                                          "all_fields_match": True})
                print("verified matrix:", label, flush=True)
        report["official_calls"] = 0
        report["grok_4_7"] = {"status": "pending", "calibrated_samples": 0,
                              "MAPE_percent": None, "max_APE_percent": None}
        target = ROOT / ".cache/new-tokenizers-report.json"
        target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(target)
        print(json.dumps({k:v for k,v in report.items() if k != "matrix"}, ensure_ascii=True))
    finally:
        server.shutdown()
        server.server_close()
        thread.join()

if __name__ == "__main__":
    main_verify()
