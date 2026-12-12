#!/usr/bin/env python3
"""Copy a preset and expose its structure for review without rendering it."""

import argparse
import hashlib
import json
import re
from pathlib import Path


def dump(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def fence(text, language=""):
    width = max((len(run) for run in re.findall(r"`+", text)), default=0)
    marker = "`" * max(3, width + 1)
    return f"{marker}{language}\n{text}\n{marker}"


def matching_indices(definitions):
    indices = {}
    for index, definition in enumerate(definitions):
        if isinstance(definition, dict) and isinstance(definition.get("identifier"), str):
            indices.setdefault(definition["identifier"], []).append(index)
    return indices


def describe_orders(profiles, selected, indices, lines):
    preferred = []
    for i in selected:
        pointer = f"/prompt_order/{i}"
        profile = profiles[i]
        lines.extend(["", f"### `{pointer}`", ""])
        if not isinstance(profile, dict) or not isinstance(profile.get("order"), list):
            lines.append("此编排没有可读取的 `order` 数组。原始字段见 JSON 副本。")
            continue
        lines.append(f"`character_id` {dump(profile.get('character_id'))}")
        lines.extend(["", "| 编排位置 | 编排 enabled | 对应定义位置 |", "| --- | --- | --- |"])
        for j, entry in enumerate(profile["order"]):
            at = f"`{pointer}/order/{j}`"
            if not isinstance(entry, dict):
                lines.append(f"| {at} | — | 非对象条目 |")
                continue
            identifier = entry.get("identifier")
            hits = indices.get(identifier, []) if isinstance(identifier, str) else []
            enabled = dump(entry["enabled"]) if "enabled" in entry else "缺字段"
            if not hits:
                matches = "未找到匹配定义"
            else:
                matches = "、".join(f"[`/prompts/{hit}`](#prompt-{hit})" for hit in hits)
                if len(hits) > 1:
                    matches += "（重复 ID）"
            lines.append(f"| {at} | {enabled.replace('|', '&#124;')} | {matches} |")
            if entry.get("enabled") is True and len(hits) == 1:
                preferred.append(hits[0])
    return preferred


def rough_markdown(data, raw, selected):
    definitions = data["prompts"]
    profiles = data.get("prompt_order")
    profiles = profiles if isinstance(profiles, list) else []
    indices = matching_indices(definitions)
    lines = [
        "# 预设粗拆",
        "",
        "原件副本 `original.json`",
        f"SHA-256 `{hashlib.sha256(raw).hexdigest()}`",
        f"定义 {len(definitions)} 项，编排 {len(profiles)} 套。",
        "",
        "## 编排",
    ]
    if not profiles:
        lines.append("原件没有可读取的编排列表。")
    preferred = describe_orders(profiles, selected, indices, lines)
    lines.extend(["", "## 原文与定义字段", "", "先列所展示编排中明确启用且能唯一定位的定义，再列其余定义。"])
    for index in dict.fromkeys(preferred + list(range(len(definitions)))):
        item = definitions[index]
        lines.extend(["", f'<a id="prompt-{index}"></a>', f"### `/prompts/{index}`", ""])
        if not isinstance(item, dict):
            lines.append(fence(dump(item), "json"))
            continue
        body = item.get("content")
        meta = {key: value for key, value in item.items() if key != "content" or not isinstance(body, str)}
        lines.append(fence(dump(meta), "json"))
        if isinstance(body, str):
            lines.extend(["", f"正文 `/prompts/{index}/content`", "", fence(body, "text")])
    fields = [key for key in data if key not in {"prompts", "prompt_order"}]
    lines.extend(["", "## 其余顶层字段", "", fence(dump(fields), "json"), "", "字段原值及扩展内容见 `original.json`。"])
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description="静态提取 SillyTavern 预设的原文和编排。")
    parser.add_argument("preset", type=Path, help="预设 JSON 文件")
    parser.add_argument("output", type=Path, help="新的输出目录")
    parser.add_argument("--profile", type=int, help="只展示指定编排的数组索引，索引从 0 开始")
    args = parser.parse_args()
    try:
        raw = args.preset.read_bytes()
        data = json.loads(raw.decode("utf-8-sig"))
        if not isinstance(data, dict) or not isinstance(data.get("prompts"), list):
            parser.error("预设根节点必须是带 prompts 数组的 JSON 对象。")
        profiles = data.get("prompt_order")
        count = len(profiles) if isinstance(profiles, list) else 0
        if args.profile is not None and not 0 <= args.profile < count:
            parser.error(f"编排索引超出范围。原件有 {count} 套编排。")
        selected = range(count) if args.profile is None else [args.profile]
        report = rough_markdown(data, raw, selected).encode("utf-8")
        args.output.mkdir(parents=True)
        (args.output / "original.json").write_bytes(raw)
        (args.output / "粗拆.md").write_bytes(report)
    except (OSError, ValueError) as error:
        parser.exit(1, f"粗拆失败：{error}\n")
    print(f"已输出 {args.output / '粗拆.md'} 和 {args.output / 'original.json'}")


if __name__ == "__main__":
    main()
