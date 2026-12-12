#!/usr/bin/env python3
"""Cluster documents and standalone images by their SiliconFlow embeddings."""

import argparse
import base64
from contextlib import closing
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from threadpoolctl import threadpool_limits

MODEL = "Qwen/Qwen3-VL-Embedding-8B"
ENDPOINT = "https://api.siliconflow.cn/v1/embeddings"
DIMENSIONS = 4096
CHUNK_CHARS = 3000
TEXT_BATCH_SIZE = 8
TEXT_SUFFIXES = {".txt", ".md", ".markdown", ".csv", ".tsv", ".json", ".jsonl"}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
SUPPORTED = TEXT_SUFFIXES | IMAGE_SUFFIXES | {".docx", ".pdf"}
WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


@dataclass
class Sample:
    path: Path
    name: str
    chunks: list[str] | None  # None marks a standalone image.


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def find_files(source, output):
    if source.is_file():
        return [source]
    files = []
    for root, dirs, names in os.walk(source):
        folder = Path(root)
        dirs[:] = [
            name for name in dirs
            if not name.startswith(".") and folder / name != output
        ]
        files.extend(
            folder / name for name in names
            if not name.startswith(".")
            and not (folder / name).is_symlink()
            and (folder / name).is_file()
        )
    return sorted(files)


def read_text(path):
    if path.suffix.lower() == ".docx":
        with ZipFile(path) as document:
            root = ElementTree.fromstring(document.read("word/document.xml"))
        return "\n".join(
            "".join(node.text or "" for node in para.iter(WORD + "t"))
            for para in root.iter(WORD + "p")
        )
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader
        return "\n\n".join(page.extract_text() or "" for page in PdfReader(path).pages)
    raw = path.read_bytes()
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("gb18030")


def split_text(text):
    chunks = []
    text = text.strip()
    start = 0
    while start < len(text):
        end = min(start + CHUNK_CHARS, len(text))
        if end < len(text):
            window_start = start + CHUNK_CHARS // 2
            boundary = max(text.rfind(char, window_start, end) for char in "\n。！？")
            if boundary >= window_start:
                end = boundary + 1
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start = end
    return chunks


def load_samples(source, output):
    from pypdf.errors import PdfReadError

    base = source if source.is_dir() else source.parent
    samples, skipped = [], []
    for path in find_files(source, output):
        name = path.relative_to(base).as_posix()
        suffix = path.suffix.lower()
        try:
            if suffix not in SUPPORTED:
                raise ValueError("不支持的格式")
            if suffix in IMAGE_SUFFIXES:
                with path.open("rb") as image:
                    header = image.read(12)
                valid_headers = {
                    ".png": header.startswith(b"\x89PNG\r\n\x1a\n"),
                    ".jpg": header.startswith(b"\xff\xd8\xff"),
                    ".jpeg": header.startswith(b"\xff\xd8\xff"),
                    ".webp": header[:4] == b"RIFF" and header[8:12] == b"WEBP",
                }
                if not valid_headers[suffix]:
                    raise ValueError("图片文件头与扩展名不符")
                chunks = None
            else:
                chunks = split_text(read_text(path))
                if not chunks:
                    raise ValueError("提取不到正文" + ("，请检查文字层" if suffix == ".pdf" else ""))
            samples.append(Sample(path, name, chunks))
        except (OSError, ValueError, BadZipFile, KeyError, ElementTree.ParseError, PdfReadError) as error:
            skipped.append({"path": name, "reason": str(error)})
    return samples, skipped


def unit_vector(vector):
    norm = np.linalg.norm(vector)
    if not np.isfinite(norm) or norm == 0:
        raise RuntimeError("收到无效的向量")
    return vector / norm


class Embedder:
    def __init__(self, cache):
        self.cache = cache
        self.opener = build_opener(NoRedirect())
        self.cache.execute(
            "CREATE TABLE IF NOT EXISTS embeddings (key TEXT PRIMARY KEY, vector BLOB NOT NULL)"
        )
        self.requests = 0

    def request(self, items):
        key = os.environ.get("SILICONFLOW_API_KEY", "").strip()
        if not key:
            raise RuntimeError("请在运行环境配置 SILICONFLOW_API_KEY，或先用 --dry-run 盘点")
        payload = {"model": MODEL, "input": items, "encoding_format": "float"}
        request = Request(
            ENDPOINT,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            method="POST",
        )
        for attempt in range(4):
            self.requests += 1
            try:
                with self.opener.open(request, timeout=90) as response:
                    result = json.load(response)
                break
            except HTTPError as error:
                code = error.code
                retry_after = error.headers.get("Retry-After", "")
                error.close()
                if attempt == 3 or code not in {408, 429, 500, 502, 503, 504}:
                    tip = {401: "请检查 API Key", 403: "请检查模型访问权限", 413: "请减小图片大小"}
                    raise RuntimeError(f"硅基流动返回 HTTP {code}。{tip.get(code, '')}") from None
                delay = min(int(retry_after), 60) if retry_after.isascii() and retry_after.isdecimal() else 2 ** attempt
            except (URLError, TimeoutError, ConnectionError):
                if attempt == 3:
                    raise RuntimeError("无法连接硅基流动，请检查网络后重跑") from None
                delay = 2 ** attempt
            except ValueError:
                raise RuntimeError("硅基流动返回了无效 JSON") from None
            time.sleep(delay)

        try:
            indexed = sorted(result["data"], key=lambda row: row["index"])
            if [row["index"] for row in indexed] != list(range(len(items))):
                raise ValueError("返回向量与输入无法逐项对应")
            vectors = np.asarray([row["embedding"] for row in indexed], dtype="<f4")
            if vectors.shape != (len(items), DIMENSIONS):
                raise ValueError(f"返回的向量形状为 {vectors.shape}，预期每项 {DIMENSIONS} 维")
            return [unit_vector(vector) for vector in vectors]
        except (KeyError, TypeError, ValueError) as error:
            raise RuntimeError(f"硅基流动响应格式异常：{error}") from None

    def embed(self, items):
        keys = [
            hashlib.sha256(
                json.dumps([ENDPOINT, MODEL, DIMENSIONS, item], ensure_ascii=False).encode("utf-8")
            ).hexdigest()
            for item in items
        ]
        vectors, missing = {}, {}
        for key, item in zip(keys, items):
            row = self.cache.execute("SELECT vector FROM embeddings WHERE key = ?", (key,)).fetchone()
            if row is None:
                missing[key] = item
            else:
                vectors[key] = np.frombuffer(row[0], dtype="<f4")
        if missing:
            new_vectors = dict(zip(missing, self.request(list(missing.values()))))
            with self.cache:
                self.cache.executemany(
                    "INSERT OR REPLACE INTO embeddings VALUES (?, ?)",
                    [(key, vector.tobytes()) for key, vector in new_vectors.items()],
                )
            vectors.update(new_vectors)
        return [vectors[key] for key in keys]


def file_vectors(samples, embedder):
    chunks = list(dict.fromkeys(chunk for sample in samples for chunk in (sample.chunks or [])))
    text_vectors = {}
    for start in range(0, len(chunks), TEXT_BATCH_SIZE):
        batch = chunks[start:start + TEXT_BATCH_SIZE]
        text_vectors.update(zip(batch, embedder.embed(batch), strict=True))

    vectors = []
    for sample in samples:
        if sample.chunks is None:
            encoded = base64.b64encode(sample.path.read_bytes()).decode("ascii")
            try:
                vector, = embedder.embed([{"image": encoded}])
            except RuntimeError as error:
                raise RuntimeError(f"{sample.name}：{error}") from None
        else:
            parts = [text_vectors[chunk] for chunk in sample.chunks]
            weights = [len(chunk) for chunk in sample.chunks]
            vector = unit_vector(np.average(parts, axis=0, weights=weights))
        vectors.append(vector)
    return np.array(vectors, dtype=np.float32)


def cluster(samples, vectors, requested_k):
    size = len(samples)
    distinct = len(np.unique(vectors, axis=0))
    if requested_k is not None and requested_k > distinct:
        raise ValueError(f"只有 {distinct} 个不同向量，请减少簇数")
    k = requested_k or min(8, distinct, max(1, size - 1), max(2, round(math.sqrt(size))))
    with threadpool_limits(limits=2):
        fit = KMeans(n_clusters=k, n_init=10, random_state=42).fit(vectors)
        labels = fit.labels_
        # Sample large runs and omit the score if the sample cannot support it.
        indices = np.arange(size)
        if size > 1000:
            indices = np.random.default_rng(42).choice(size, size=1000, replace=False)
        sampled_labels = labels[indices]
        sampled_k = len(np.unique(sampled_labels))
        silhouette = None
        if 1 < sampled_k < len(indices):
            silhouette = float(silhouette_score(vectors[indices], sampled_labels, metric="cosine"))

    groups = []
    for label in np.unique(labels):
        centroid = fit.cluster_centers_[label]
        norm = np.linalg.norm(centroid)
        if norm > 0:
            groups.append((label, np.clip(vectors @ (centroid / norm), -1, 1)))
        else:
            groups.append((label, np.zeros(size)))
    groups.sort(key=lambda group: min(samples[i].name for i in np.flatnonzero(labels == group[0])))

    result = []
    for cluster_id, (label, scores) in enumerate(groups, start=1):
        other_scores = [values for other, values in groups if other != label]
        members = []
        for i in sorted(np.flatnonzero(labels == label), key=lambda i: (-scores[i], samples[i].name)):
            sample = samples[i]
            margin = round(float(scores[i] - max(values[i] for values in other_scores)), 6) if other_scores else None
            members.append({
                "path": sample.name,
                "kind": "image" if sample.chunks is None else "text",
                "chunks": len(sample.chunks or [None]),
                "similarity": round(float(scores[i]), 6),
                "margin": margin,
            })
        result.append({
            "id": cluster_id,
            "size": len(members),
            "representatives": [member["path"] for member in members[:3]],
            "members": members,
        })
    return k, result, silhouette


def write_report(path, report):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as output:
        temp = Path(output.name)
        try:
            json.dump(report, output, ensure_ascii=False, indent=2, allow_nan=False)
            output.write("\n")
            output.close()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description="用硅基流动按主题聚类文档和图片")
    parser.add_argument("source", type=Path, help="源文件或目录")
    parser.add_argument("--output", type=Path, required=True, help="报告和向量缓存目录")
    parser.add_argument("--clusters", type=int, help="指定簇数")
    parser.add_argument("--dry-run", action="store_true", help="仅盘点文件，不请求 API")
    args = parser.parse_args()
    source, output = args.source.resolve(), args.output.resolve()
    if not (source.is_dir() or source.is_file()):
        parser.error("源文件或目录不存在")
    if output == source or output.is_file() or source in {
        output / "clusters.json", output / "embeddings.sqlite3",
    }:
        parser.error("请指定独立的输出目录")
    if args.clusters is not None and args.clusters < 1:
        parser.error("簇数至少为 1")

    samples, skipped = load_samples(source, output)
    scan = {
        "source": str(source),
        "files": len(samples),
        "text_chunks": sum(len(sample.chunks or []) for sample in samples),
        "images": sum(sample.chunks is None for sample in samples),
        "skipped": skipped,
    }
    if args.dry_run:
        print(json.dumps(scan, ensure_ascii=False, indent=2))
        return
    if not samples or (args.clusters is not None and args.clusters > len(samples)):
        print(json.dumps(scan, ensure_ascii=False, indent=2), file=sys.stderr)
        parser.error("没有可用文件，或指定簇数超过了可用文件数")
    if args.clusters is not None and args.clusters == len(samples) and len(samples) > 1:
        print("指定簇数等于文件数，若向量均不同，每个文件将单独成簇。", file=sys.stderr)

    output.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(output / "embeddings.sqlite3", timeout=30)) as cache:
        embedder = Embedder(cache)
        vectors = file_vectors(samples, embedder)
        k, groups, silhouette = cluster(samples, vectors, args.clusters)
    boundary_files = sorted(
        ({"path": member["path"], "cluster": group["id"], "margin": member["margin"]}
         for group in groups for member in group["members"] if member["margin"] is not None),
        key=lambda row: (row["margin"], row["path"]),
    )[:10]
    report = {
        **scan,
        "model": MODEL,
        "dimensions": DIMENSIONS,
        "api_requests": embedder.requests,
        "requested_clusters": args.clusters,
        "kmeans_clusters": k,
        "actual_clusters": len(groups),
        "cosine_silhouette": silhouette,
        "clusters": groups,
        "boundary_files": boundary_files,
    }
    report_path = output / "clusters.json"
    write_report(report_path, report)
    print(f"{len(samples)} 个文件，{len(groups)} 簇，跳过 {len(skipped)} 个。报告：{report_path}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, sqlite3.Error) as error:
        print(f"聚类失败：{error}", file=sys.stderr)
        sys.exit(1)
