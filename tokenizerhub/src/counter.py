from __future__ import annotations

import os
import hashlib
import threading
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from .registry import MODELS, TOKENIZERS, ModelSpec, TokenizerSpec, featured_models, count_metadata


TIKTOKEN_IO_LOCK = threading.RLock()

TIKTOKEN_PATTERNS = {
    "kimi-k3": "|".join((
        r"[\p{Han}]+",
        r"[^\r\n\p{L}\p{N}]?[\p{Lu}\p{Lt}\p{Lm}\p{Lo}\p{M}&&[^\p{Han}]]*[\p{Ll}\p{Lm}\p{Lo}\p{M}&&[^\p{Han}]]+(?i:'s|'t|'re|'ve|'m|'ll|'d)?",
        r"[^\r\n\p{L}\p{N}]?[\p{Lu}\p{Lt}\p{Lm}\p{Lo}\p{M}&&[^\p{Han}]]+[\p{Ll}\p{Lm}\p{Lo}\p{M}&&[^\p{Han}]]*(?i:'s|'t|'re|'ve|'m|'ll|'d)?",
        r"\p{N}{1,3}",
        r" ?[^\s\p{L}\p{N}]+[\r\n]*",
        r"\s*[\r\n]+",
        r"\s+(?!\S)",
        r"\s+",
    )),
    "llama4-o200k": r"[^\r\n\p{L}\p{N}]?[\p{Lu}\p{Lt}\p{Lm}\p{Lo}\p{M}]*[\p{Ll}\p{Lm}\p{Lo}\p{M}]+(?i:'s|'t|'re|'ve|'m|'ll|'d)?|[^\r\n\p{L}\p{N}]?[\p{Lu}\p{Lt}\p{Lm}\p{Lo}\p{M}]+[\p{Ll}\p{Lm}\p{Lo}\p{M}]*(?i:'s|'t|'re|'ve|'m|'ll|'d)?|\p{N}{1,3}| ?[^\s\p{L}\p{N}]+[\r\n/]*|\s*[\r\n]+|\s+(?!\S)|\s+",
}


def _gpt2_byte_decoder() -> dict[str, int]:
    bytes_list = list(range(ord("!"), ord("~") + 1))
    bytes_list += list(range(ord("¡"), ord("¬") + 1))
    bytes_list += list(range(ord("®"), ord("ÿ") + 1))
    chars = bytes_list[:]
    next_char = 0
    for value in range(256):
        if value not in bytes_list:
            bytes_list.append(value)
            chars.append(256 + next_char)
            next_char += 1
    return {chr(char): value for value, char in zip(bytes_list, chars)}


GPT2_BYTE_DECODER = _gpt2_byte_decoder()


def _token_string_to_bytes(token: str) -> bytes:
    """Decode common byte-level BPE and SentencePiece token surfaces."""
    output = bytearray()
    index = 0
    while index < len(token):
        if token.startswith("<0x", index) and index + 5 < len(token) and token[index + 5] == ">":
            try:
                output.append(int(token[index + 3:index + 5], 16))
                index += 6
                continue
            except ValueError:
                pass
        char = token[index]
        if char in GPT2_BYTE_DECODER:
            output.append(GPT2_BYTE_DECODER[char])
        elif char == "▁":
            output.extend(b" ")
        else:
            output.extend(char.encode("utf-8"))
        index += 1
    return bytes(output)


class TokenizerUnavailable(RuntimeError):
    """Raised when an exact tokenizer cannot be loaded."""


@dataclass(frozen=True)
class CountResult:
    model_id: str
    model_name: str
    family: str
    tokenizer_id: str
    tokenizer_name: str
    logo: str
    token_count: int | None
    status: str
    error: str | None = None
    implementation_source: str | None = None
    applicable_models: tuple[str, ...] = ()
    algorithm: str | None = None
    count_type: str = "exact"
    accuracy_note: str | None = None
    body_count_note: str | None = None
    version: str | None = None
    asset_revision: str | None = None
    dependency_versions: dict | None = None


class TokenizerCounter:
    """Loads exact tokenizers lazily and keeps UI concerns out of counting."""

    def __init__(self, root: Path, allow_download: bool = False):
        self.root = root
        self.allow_download = allow_download
        self.cache = root / ".cache"
        self.resources = root / "local-resources"
        self._loaded: dict[str, object] = {}
        self._lock = threading.RLock()

    def local_asset(self, relative: Path) -> Path:
        bundled = self.resources / relative
        return bundled if bundled.is_file() else self.cache / relative

    def hf_asset(self, spec: TokenizerSpec, filename: str) -> Path:
        repo_dir = "models--" + spec.source.replace("/", "--")
        relative = Path("huggingface", repo_dir, "snapshots", spec.revision, filename)
        path = self.local_asset(relative)
        if path.is_file():
            return path
        from huggingface_hub import hf_hub_download

        return Path(hf_hub_download(
            repo_id=spec.source,
            filename=filename,
            revision=spec.revision,
            cache_dir=self.cache / "huggingface",
            local_files_only=not self.allow_download,
        ))

    def _load(self, spec: TokenizerSpec) -> object:
        with self._lock:
            if spec.id in self._loaded:
                return self._loaded[spec.id]
            try:
                loaded = self._load_uncached(spec)
            except Exception as exc:  # Dependency and network errors need a useful UI message.
                raise TokenizerUnavailable(f"{spec.name} 加载失败：{exc}") from exc
            self._loaded[spec.id] = loaded
            return loaded

    def _load_uncached(self, spec: TokenizerSpec) -> object:
        if spec.backend == "gemma4-alias":
            return self._load(TOKENIZERS["gemma4"])
        if spec.backend == "ctok-local":
            from .claude_local import ClaudeLocal
            if "__claude_engine" not in self._loaded:
                self._loaded["__claude_engine"] = ClaudeLocal(self.root)
            return self._loaded["__claude_engine"]

        if spec.backend == "tiktoken":
            import tiktoken

            encoding_url = "https://openaipublic.blob.core.windows.net/encodings/o200k_base.tiktoken"
            cache_key = hashlib.sha1(encoding_url.encode()).hexdigest()
            cache_file = self.local_asset(Path("tiktoken", cache_key))
            if not self.allow_download and not cache_file.is_file():
                raise FileNotFoundError("本地词表缺失，请在完整解压的目录使用，或运行 main.py --prepare")
            import tiktoken.load
            with TIKTOKEN_IO_LOCK:
                previous_cache = os.environ.get("TIKTOKEN_CACHE_DIR")
                original_read = tiktoken.load.read_file

                def read_local_only(path):
                    if str(path).startswith(("https://", "http://")):
                        raise FileNotFoundError("本地词表缓存缺失或损坏，请重新解压或运行 main.py --prepare")
                    return original_read(path)

                os.environ["TIKTOKEN_CACHE_DIR"] = str(cache_file.parent)
                if not self.allow_download:
                    tiktoken.load.read_file = read_local_only
                try:
                    return tiktoken.get_encoding(spec.encoding or "")
                finally:
                    tiktoken.load.read_file = original_read
                    if previous_cache is None:
                        os.environ.pop("TIKTOKEN_CACHE_DIR", None)
                    else:
                        os.environ["TIKTOKEN_CACHE_DIR"] = previous_cache

        if spec.backend == "huggingface-tokenizers":
            from tokenizers import Tokenizer

            path = self.hf_asset(spec, spec.filename or "tokenizer.json")
            return Tokenizer.from_file(str(path))

        if spec.backend == "tiktoken-file":
            import tiktoken
            from tiktoken.load import load_tiktoken_bpe

            if spec.url:
                path = self.local_asset(
                    Path("tokenizer-assets", spec.id, Path(spec.filename or "tokenizer.model").name)
                )
                if not path.exists():
                    if not self.allow_download:
                        raise FileNotFoundError("本地缓存不存在，请先运行 python main.py --prepare")
                    path.parent.mkdir(parents=True, exist_ok=True)
                    temp = path.with_suffix(".tmp")
                    try:
                        urllib.request.urlretrieve(spec.url, temp)
                        temp.replace(path)
                    finally:
                        temp.unlink(missing_ok=True)
            else:
                path = self.hf_asset(spec, spec.filename or "tokenizer.model")
            mergeable_ranks = load_tiktoken_bpe(str(path))
            return tiktoken.Encoding(
                name=spec.id,
                pat_str=TIKTOKEN_PATTERNS[spec.pattern or ""],
                mergeable_ranks=mergeable_ranks,
                special_tokens={},
            )

        raise ValueError(f"未知 tokenizer backend：{spec.backend}")

    def count_with_tokenizer(self, text: str, tokenizer_id: str) -> int:
        spec = TOKENIZERS[tokenizer_id]
        tokenizer = self._load(spec)
        if spec.backend in {"tiktoken", "tiktoken-file"}:
            return len(tokenizer.encode(text, disallowed_special=()))
        if spec.backend in {"huggingface-tokenizers", "gemma4-alias"}:
            return len(tokenizer.encode(text, add_special_tokens=False).ids)
        if spec.backend == "ctok-local":
            try:
                return tokenizer.count(text, tokenizer_id)
            except Exception as exc:
                raise TokenizerUnavailable(f"{spec.name} 计数失败：{exc}") from exc
        raise ValueError(f"未知 tokenizer backend：{spec.backend}")

    def token_byte_pieces(self, text: str, tokenizer_id: str) -> tuple[bytes, ...]:
        """Return the decoded byte piece for every bare-text token.

        The returned sequence preserves token boundaries. It deliberately does
        not apply a chat template or add special tokens, so it is suitable for
        comparing tokenizer behavior across different backends.
        """
        spec = TOKENIZERS[tokenizer_id]
        tokenizer = self._load(spec)
        if spec.backend in {"tiktoken", "tiktoken-file"}:
            token_ids = tokenizer.encode(text, disallowed_special=())
            return tuple(tokenizer.decode_single_token_bytes(token_id) for token_id in token_ids)
        if spec.backend in {"huggingface-tokenizers", "gemma4-alias"}:
            encoding = tokenizer.encode(text, add_special_tokens=False)
            return tuple(_token_string_to_bytes(token) for token in encoding.tokens)
        raise ValueError(f"未知 tokenizer backend：{spec.backend}")

    def count_model(self, text: str, model: ModelSpec) -> CountResult:
        tokenizer = TOKENIZERS[model.tokenizer_id]
        try:
            count = self.count_with_tokenizer(text, model.tokenizer_id)
            return CountResult(
                model.id, model.name, model.family, tokenizer.id,
                tokenizer.name, model.logo, count, "ready", **count_metadata(tokenizer),
            )
        except TokenizerUnavailable as exc:
            return CountResult(
                model.id, model.name, model.family, tokenizer.id,
                tokenizer.name, model.logo, None, "error", str(exc), **count_metadata(tokenizer),
            )

    def count_featured(self, text: str) -> list[CountResult]:
        return [self.count_model(text, model) for model in featured_models()]

    def prepare(self) -> list[str]:
        prepared = []
        for tokenizer_id, spec in TOKENIZERS.items():
            self._load(spec)
            prepared.append(tokenizer_id)
        return prepared

    @staticmethod
    def model_for(model_id: str) -> ModelSpec:
        return next(model for model in MODELS if model.id == model_id)
