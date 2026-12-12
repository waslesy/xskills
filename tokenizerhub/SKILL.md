---
name: tokenizerhub
description: 使用本地 TokenizerHub 统计 UTF-8 文本的 token 数、比较不同分词器，或比较 Prompt 修改前后的长度。
---

# TokenizerHub

直接打开同目录的 `TokenizerHub.html` 可以离线计数和导出。使用 CLI 时需要 Python 3.11+。计入 Claude 项时需要 PATH 上的 Node.js 22.13+。

以实际找到的本 `SKILL.md` 所在目录定位 `requirements.txt` 和 `tokenizerhub.py`。下面的 `<工具目录>` 换成该目录，装依赖和执行命令使用同一个 Python。可以在用户的工作目录执行，`prompt.txt` 相对于该工作目录，也可传绝对路径。

```text
python -m pip install -r "<工具目录>/requirements.txt"
python "<工具目录>/tokenizerhub.py" --file "prompt.txt" --tokenizer all --format json --offline
python "<工具目录>/tokenizerhub.py" --file "prompt.txt" --tokenizer claude_v4_8 --format json --offline
python "<工具目录>/tokenizerhub.py" --tokenizer list
```

完整解压的 ZIP 会就地读取所附词表。仅有源码且没有 `local-resources` 时，可运行 `python "<工具目录>/main.py" --prepare` 联网准备词表。日常计数使用本地词表。其他部署和验证命令见同目录的 `README.md`。

`--tokenizer` 默认 `all`；`list` 无需文件，也不加载词表。交付时默认可用的分词器 ID 为：`openai-o200k`、`qwen3`、`deepseek-v3.2`、`gemma4`、`glm5`、`kimi-k3`、`llama4`、`mistral4`、`hunyuan`、`mimo-v2.6`、`nemotron3`、`minimax-m2.7`、`claude_v3`、`claude_v4_7`、`claude_v4_8`、`claude_v5`、`gemini_gemma4`。使用 `--tokenizer list` 查询当前注册列表及显示名称。CLI 保留全部 17 项；网页将 qwen3/mimo-v2.6、mistral4/nemotron3 合并为 15 张结果卡。`grok_4_7_approx` 尚未接入，不在 all/list 中；`grok2_proxy` 已取消推荐。

UTF-8 输入原样读取，保留空格、CRLF、LF、CR 和末尾换行。不添加 chat template、BOS/EOS 或固定消息开销；Claude 使用下述正文等价近似及边界规则。输出 JSON 的 `text_length` 是 Python Unicode 字符数（CRLF 算两个字符），`results` 中包含实际 `tokenizer_id`、`tokenizer_name`、`token_count` 和现有 `status`：`ready` 仅表示成功计数，`error` 表示未能计数，附 `error` 原因。新增 `count_type` 区分 `exact` 与 `approximate`；`implementation_source`、`applicable_models`、`algorithm`、`accuracy_note`、`body_count_note` 给出来源、实际适用版本和口径。默认 all 全部本地运行，官方接口仅供校准，正常调用不需要 API 密钥。日志写 stderr；退出码 0 为成功，1 为文件或分词器加载失败，2 为参数错误。部分加载失败时仍输出其余结果，不能把失败项当作 0。

比较 Prompt 前后稿时，分别对两个原始 UTF-8 文件运行上述命令，固定同一组分词器、缓存版本、`--offline` 设置和原文编码规则。按 `tokenizer_id` 对齐，逐项报告：原稿 token 数、修改稿 token 数、增减量（修改稿 − 原稿）、变化比例（增减量 / 原稿 × 100%）；原稿为 0 时比例写“不适用”，仍报告增减量。仅对两稿均为 `ready` 的项计算；任何失败项单独报告。不要修改空白或换行后再计数，也不要把不同分词器的计数相加。

新增近似项的实际算法与范围：

| 名称 | 本地实现与验证范围 | 社区公开记录复测 |
|---|---|---|
| claude_v3 | ctok 1.3.0 词表、Unicode 15.1 标记重写及最小成本铺排的 TypeScript 移植；范围 Claude 3–Opus 4.6，记录模型为 claude-opus-4-6 | 98/98 一致，扣 7 token 消息开销后 MAPE 0% |
| claude_v4_7 | 同上，v4.7 词表与规则；claude-opus-4-7 | 98/98 一致，扣 11 后 MAPE 0% |
| claude_v4_8 | 同上，v4.8 边界与上游移植版换行尾部修正；claude-opus-4-8 | 98/98 一致，扣 6 后 MAPE 0%（97 条正数正文样本，另 1 条零正文也一致） |
| claude_v5 | coder/ai-tokenizer 的 claude_v5，另按模型规则忽略末尾 ASCII 空白；仅明确验证 claude-opus-5-5，勿推广为全部 Claude 5 | 98/98 一致，扣 8 后 MAPE 0%（97 条正数正文样本） |
| gemini_gemma4 | 复用现有 gemma4 的固定 Hugging Face BPE 词表与 add_special_tokens=False；近似 gemini-3-pro-preview | 56 条中 55 条计数一致（98.21% 一致率）；HTML 32 对 29，非错误率 |

Claude 使用固定版本 [coder/ai-tokenizer 6dec619](https://github.com/coder/ai-tokenizer/tree/6dec6199e91498937753508c6bc46599a22a6824/src/claude)，移植自 [ctok 1.3.0](https://github.com/sanderland/ctok/tree/8c43ffd3c7be467622a540f025516e49ef78d8b1)。[98 条记录与模型映射](https://github.com/coder/ai-tokenizer/blob/6dec6199e91498937753508c6bc46599a22a6824/src/fixtures/claude-count-tokens.json)；Gemini [56 条社区记录](https://github.com/JesseRWeigel/token-counter/blob/06801df76ad7e63cecb144ecbf12b3150929a068/tests/ground_truth_gemini.json)已扣 1 token turn wrapper。本地复测不代表刚刚重新调用了官方 API，MAPE 0% 也不保证任意输入无误差。

Claude 的“仅正文”指单条 user 消息扣除校准固定开销后的正文等价计数，仍保留 ctok 的消息边界规则：v3/v4.7 可能吸收一个开头空格，末尾换行与消息尾部一起定价；v4.8 使用上游修正，v5 还会按模型规则忽略末尾 ASCII 空白。文件读取层不裁剪、不改换行。不要把它解释为官方公开的无边界 tokenizer，也不要在结果上再次扣固定开销。空输入约定为 0。
