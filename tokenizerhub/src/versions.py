"""Pinned revisions and the actual dependency versions used by this process."""
import importlib.metadata
from functools import lru_cache
import json
import subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
DEPENDENCIES = ("tiktoken", "tokenizers", "huggingface-hub")
DEFAULTS = {"tiktoken": "0.14.0", "tokenizers": "0.22.1", "huggingface-hub": "0.35.3"}

def read_lock(root=ROOT):
    path = Path(root) / "versions.lock.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {
        "dependencies": DEFAULTS.copy(), "tokenizers": {}, "accuracy": {}
    }

@lru_cache(maxsize=1)
def installed_dependencies():
    versions = {}
    for name in DEPENDENCIES:
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = "unavailable"
    return versions

@lru_cache(maxsize=1)
def node_version():
    try:
        return subprocess.check_output(['node','--version'], text=True, creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)).strip()
    except (OSError, subprocess.CalledProcessError):
        return 'unavailable'

def version_info(spec):
    deps = installed_dependencies()
    used = (
        {"tiktoken": deps["tiktoken"]} if spec.backend in {"tiktoken", "tiktoken-file"} else
        {"tokenizers": deps["tokenizers"], "huggingface-hub": deps["huggingface-hub"]} if spec.backend in {"huggingface-tokenizers", "gemma4-alias"} else {"node": node_version()}
    )
    if spec.backend == "tiktoken-file" and not spec.url:
        used["huggingface-hub"] = deps["huggingface-hub"]
    asset = spec.revision
    if spec.backend == "gemma4-alias":
        from .registry import TOKENIZERS
        asset = TOKENIZERS["gemma4"].revision
    label = asset + ("; " + ", ".join(f"{k} {v}" for k, v in used.items()) if used else "")
    return {"version": label, "asset_revision": asset, "dependency_versions": used}
