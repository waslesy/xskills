from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class TokenizerSpec:
    id: str
    name: str
    backend: str
    source: str
    revision: str
    filename: str | None = None
    encoding: str | None = None
    pattern: str | None = None
    url: str | None = None
    implementation_source: str | None = None
    applicable_models: tuple[str, ...] = ()
    algorithm: str | None = None
    count_type: str = "exact"
    accuracy_note: str | None = None
    body_count_note: str = "Raw text only; no chat template or added special tokens."


@dataclass(frozen=True)
class ModelSpec:
    id: str
    name: str
    family: str
    tokenizer_id: str
    logo: str
    featured: bool = True


# One entry represents one actual tokenizer family. Repositories and revisions
# point to public assets published by the model vendor.
TOKENIZERS: dict[str, TokenizerSpec] = {
    "openai-o200k": TokenizerSpec(
        id="openai-o200k",
        name="o200k_base",
        backend="tiktoken",
        source="openai/tiktoken",
        revision="0.14.0",
        encoding="o200k_base",
    ),
    "qwen3": TokenizerSpec(
        id="qwen3",
        name="Qwen3 Tokenizer",
        backend="huggingface-tokenizers",
        source="Qwen/Qwen3-0.6B",
        revision="c1899de289a04d12100db370d81485cdf75e47ca",
        filename="tokenizer.json",
    ),
    "deepseek-v3.2": TokenizerSpec(
        id="deepseek-v3.2",
        name="DeepSeek-V3.2 Tokenizer",
        backend="huggingface-tokenizers",
        source="deepseek-ai/DeepSeek-V3.2",
        revision="a7e62ac04ecb2c0a54d736dc46601c5606cf10a6",
        filename="tokenizer.json",
    ),
    "gemma4": TokenizerSpec(
        id="gemma4",
        name="Gemma 4 Tokenizer",
        backend="huggingface-tokenizers",
        source="google/gemma-4-12B",
        revision="023679ed352de9bb66cc873c9009ce3482585c08",
        filename="tokenizer.json",
    ),
    "glm5": TokenizerSpec(
        id="glm5",
        name="GLM-5 Tokenizer",
        backend="huggingface-tokenizers",
        source="zai-org/GLM-5.3",
        revision="aca966e4e02791568aa6a4ced368624b3d897f42",
        filename="tokenizer.json",
    ),
    "kimi-k3": TokenizerSpec(
        id="kimi-k3",
        name="Kimi K3 TikToken",
        backend="tiktoken-file",
        source="moonshotai/Kimi-K3",
        revision="f831ab66814297da540d832a5235f8e904f29d06",
        filename="tiktoken.model",
        pattern="kimi-k3",
    ),
    "llama4": TokenizerSpec(
        id="llama4",
        name="Llama 4 TikToken",
        backend="tiktoken-file",
        source="meta-llama/llama-models",
        revision="0e0b8c519242d5833d8c11bffc1232b77ad7f301",
        filename="models/llama4/tokenizer.model",
        pattern="llama4-o200k",
        url=(
            "https://raw.githubusercontent.com/meta-llama/llama-models/"
            "0e0b8c519242d5833d8c11bffc1232b77ad7f301/models/llama4/tokenizer.model"
        ),
    ),
    "mistral4": TokenizerSpec(
        id="mistral4",
        name="Mistral 4 Tokenizer",
        backend="huggingface-tokenizers",
        source="mistralai/Mistral-Small-4-119B-2603",
        revision="a11f36bebf709121056b1dbcc943d1c6afbe494d",
        filename="tokenizer.json",
    ),
    "hunyuan": TokenizerSpec(
        id="hunyuan",
        name="Hunyuan Tokenizer",
        backend="huggingface-tokenizers",
        source="tencent/Hunyuan-MT-7B",
        revision="9305c78383f0bcc94358e08667ee2c76107877e3",
        filename="tokenizer.json",
    ),
    "mimo-v2.6": TokenizerSpec(
        id="mimo-v2.6",
        name="MiMo V2.6 Tokenizer",
        backend="huggingface-tokenizers",
        source="XiaomiMiMo/MiMo-V2.6-Flash-RL",
        revision="5711b268169967567844e1e560e8a3966da959b1",
        filename="tokenizer.json",
    ),
    "nemotron3": TokenizerSpec(
        id="nemotron3",
        name="Nemotron 3 Tokenizer",
        backend="huggingface-tokenizers",
        source="nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-FP8",
        revision="9bee19446c0dfd01f356e10979d225b2a6621944",
        filename="tokenizer.json",
    ),
    "minimax-m2.7": TokenizerSpec(
        id="minimax-m2.7",
        name="MiniMax M2.7 Tokenizer",
        backend="huggingface-tokenizers",
        source="MiniMaxAI/MiniMax-M2.7",
        revision="d494266a4affc0d2995ba1fa35c8481cbd84294b",
        filename="tokenizer.json",
    ),
}


CLAUDE_PORT_REVISION = "6dec6199e91498937753508c6bc46599a22a6824"
CLAUDE_BODY_NOTE = (
    "Single-user-message body-equivalent count, excluding calibrated fixed frame. "
    "ctok word/case markers and message-edge treatment of leading space/trailing newlines remain; "
    "not a published unframed Anthropic tokenizer. Input is never stripped by the CLI. "
)
for tokenizer_id, model, frame in (
    ("claude_v3", "claude-opus-4-6", 7),
    ("claude_v4_7", "claude-opus-4-7", 11),
    ("claude_v4_8", "claude-opus-4-8", 6),
    ("claude_v5", "claude-opus-5-5", 8),
):
    TOKENIZERS[tokenizer_id] = TokenizerSpec(
        id=tokenizer_id, name=tokenizer_id, backend="ctok-local",
        source="coder/ai-tokenizer", revision=CLAUDE_PORT_REVISION,
        filename=f"src/encoding/{tokenizer_id}.ts",
        implementation_source=(
            f"https://github.com/coder/ai-tokenizer/blob/{CLAUDE_PORT_REVISION}/src/encoding/{tokenizer_id}.ts"
        ),
        applicable_models=(model,),
        algorithm="ctok 1.3.0 measured vocabulary + Unicode 15.1 rewrite + minimum-cost tiling (local TypeScript port)",
        count_type="approximate",
        accuracy_note=(
            f"社区测试：coder/ai-tokenizer {CLAUDE_PORT_REVISION[:7]} 的 {tokenizer_id}，"
            f"{model}，98 条公开 count_tokens 记录均一致；两侧扣除固定消息开销 {frame} token 后，"
            "正数正文样本 MAPE 0%，最大误差 0%。"
            + ("比例计算排除 1 条零正文样本，该条计数也一致。" if tokenizer_id in {"claude_v4_8", "claude_v5"} else "")
            + f" 来源：https://github.com/coder/ai-tokenizer/blob/{CLAUDE_PORT_REVISION}/src/fixtures/claude-count-tokens.json"
        ),
        body_count_note=CLAUDE_BODY_NOTE + (
            "Upstream claude_v5 drops trailing ASCII whitespace; validated specifically on Opus 5.5, not every Claude 5 model."
            if tokenizer_id == "claude_v5" else
            "v4.8 uses the upstream port's corrected newline tail; fixed frame is not added."
        ),
    )

TOKENIZERS["gemini_gemma4"] = TokenizerSpec(
    id="gemini_gemma4", name="Gemma 4 (Gemini 3 Pro approximation)", backend="gemma4-alias",
    source="JesseRWeigel/token-counter", revision="06801df76ad7e63cecb144ecbf12b3150929a068",
    implementation_source="https://github.com/JesseRWeigel/token-counter/tree/06801df76ad7e63cecb144ecbf12b3150929a068",
    applicable_models=("gemini-3-pro-preview",),
    algorithm="Reuse existing gemma4 Hugging Face BPE tokenizer and pinned vocabulary; add_special_tokens=False",
    count_type="approximate",
    accuracy_note=(
        "Gemma 4 近似；社区测试：JesseRWeigel/token-counter 的 gemini-3-pro-preview "
        "公开 countTokens 记录（已扣 1 个 turn wrapper），本地复测 56 条中 55 条计数一致（98.21% 一致率）；"
        "HTML 样本本地 32、记录 29。这是计数一致率，不是误差率。"
        " 来源：https://github.com/JesseRWeigel/token-counter/blob/06801df76ad7e63cecb144ecbf12b3150929a068/tests/ground_truth_gemini.json"
    ),
)


def count_metadata(spec: TokenizerSpec) -> dict:
    from .versions import version_info
    return {
        **version_info(spec),
        "implementation_source": spec.implementation_source or spec.url or (
            f"https://huggingface.co/{spec.source}/tree/{spec.revision}"
            if spec.backend == "huggingface-tokenizers" else f"https://github.com/{spec.source}"
        ),
        "applicable_models": spec.applicable_models,
        "algorithm": spec.algorithm or spec.backend,
        "count_type": spec.count_type,
        "accuracy_note": spec.accuracy_note,
        "body_count_note": spec.body_count_note,
    }


# These assets are kept in the registry for auditability, but their fixed
# corpus byte-piece behavior is identical. They share one visible family card.
TOKENIZER_CANONICAL_IDS: dict[str, str] = {
    "qwen3": "qwen3",
    "mimo-v2.6": "qwen3",
    "mistral4": "mistral4",
    "nemotron3": "mistral4",
}


# Model/family labels stay separate from tokenizer definitions. There is one
# representative per tokenizer family; parameter sizes do not create cards.
MODELS: tuple[ModelSpec, ...] = (
    ModelSpec("gpt-5-family", "GPT-5 family", "OpenAI", "openai-o200k", "openai.svg"),
    ModelSpec("qwen3-family", "Qwen3 family", "Alibaba Cloud", "qwen3", "qwen-color.svg"),
    ModelSpec("deepseek-v3.2-family", "DeepSeek V3.2", "DeepSeek", "deepseek-v3.2", "deepseek-color.svg"),
    ModelSpec("gemma4-family", "Gemma 4", "Google", "gemma4", "gemma-color.svg"),
    ModelSpec("glm5-family", "GLM-5 family", "Z.ai", "glm5", "glm.svg"),
    ModelSpec("kimi-k3-family", "Kimi K3", "Moonshot AI", "kimi-k3", "kimi-color.svg"),
    ModelSpec("llama4-family", "Llama 4", "Meta", "llama4", "meta-color.svg"),
    ModelSpec("mistral4-family", "Mistral 4", "Mistral AI", "mistral4", "mistral-color.svg"),
    ModelSpec("hunyuan-family", "Hunyuan", "Tencent", "hunyuan", "hunyuan-color.svg"),
    ModelSpec("mimo-v2.6-family", "MiMo V2.6", "Xiaomi", "mimo-v2.6", "xiaomimimo-color.svg"),
    ModelSpec("nemotron3-family", "Nemotron 3", "NVIDIA", "nemotron3", "nvidia-color.svg"),
    ModelSpec("minimax-m2.7-family", "MiniMax M2.7", "MiniMax", "minimax-m2.7", "minimax-color.svg"),
    ModelSpec("claude-v3-family", "Claude 3–Opus 4.6", "Anthropic", "claude_v3", "claude-color.svg"),
    ModelSpec("claude-v47-family", "Claude Opus 4.7", "Anthropic", "claude_v4_7", "claude-color.svg"),
    ModelSpec("claude-v48-family", "Claude Opus 4.8", "Anthropic", "claude_v4_8", "claude-color.svg"),
    ModelSpec("claude-v5-family", "Claude Opus 5.5", "Anthropic", "claude_v5", "claude-color.svg"),
    ModelSpec("gemini-gemma4-family", "Gemini 3 Pro (preview)", "Google", "gemini_gemma4", "gemini-color.svg"),
)


def featured_models() -> list[ModelSpec]:
    seen: set[str] = set()
    featured = []
    for model in MODELS:
        canonical_id = canonical_tokenizer_id(model.tokenizer_id)
        if model.featured and canonical_id not in seen:
            seen.add(canonical_id)
            featured.append(model)
    return featured


def canonical_tokenizer_id(tokenizer_id: str) -> str:
    return TOKENIZER_CANONICAL_IDS.get(tokenizer_id, tokenizer_id)


def canonical_tokenizers() -> list[TokenizerSpec]:
    seen: set[str] = set()
    result = []
    for tokenizer_id, spec in TOKENIZERS.items():
        canonical_id = canonical_tokenizer_id(tokenizer_id)
        if canonical_id in seen:
            continue
        seen.add(canonical_id)
        result.append(spec)
    return result


# Apply the pinned local tokenizer versions and accuracy notes.
from dataclasses import replace as _replace
from .versions import read_lock as _read_lock
_version_lock = _read_lock()
for _id, _values in _version_lock.get("tokenizers", {}).items():
    if _id in TOKENIZERS:
        TOKENIZERS[_id] = _replace(TOKENIZERS[_id], **_values)
for _id, _note in _version_lock.get("accuracy", {}).items():
    if _id in TOKENIZERS:
        TOKENIZERS[_id] = _replace(TOKENIZERS[_id], accuracy_note=_note)

def public_registry() -> dict[str, object]:
    models = [
        {
            **asdict(model),
            "tokenizer_id": canonical_tokenizer_id(model.tokenizer_id),
        }
        for model in MODELS
    ]
    return {
        "tokenizers": [{**asdict(spec), **count_metadata(spec)} for spec in canonical_tokenizers()],
        "models": models,
        "featured_model_ids": [model.id for model in featured_models()],
    }
