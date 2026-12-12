"""Local ctok port shared with the standalone HTML worker."""
import atexit
import json
import subprocess
import threading


class ClaudeLocal:
    def __init__(self, root):
        self.lock = threading.Lock()
        self.process = subprocess.Popen(
            ["node", str(root / "scripts/claude_runner.cjs")],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=None,
            text=True, encoding="utf-8",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        atexit.register(self.close)

    def count(self, text, tokenizer_id):
        with self.lock:
            if self.process.poll() is not None:
                raise RuntimeError("Local Claude engine exited")
            self.process.stdin.write(json.dumps({"text": text, "tokenizer_id": tokenizer_id}) + "\n")
            self.process.stdin.flush()
            response = json.loads(self.process.stdout.readline())
            if "error" in response:
                raise RuntimeError(response["error"])
            return response["token_count"]

    def close(self):
        if self.process.poll() is None:
            self.process.terminate()
            self.process.wait(timeout=5)
        self.process.stdin.close()
        self.process.stdout.close()
