---
name: cluster-files-siliconflow
description: 用硅基流动 Qwen3-VL-Embedding-8B 按主题聚类一批本地文档、帖子、截图和图片。用于文件夹语义粗分、目录归档前盘点、文档级分类，以及给后续同簇主题归并提供文件清单。
---

# 硅基流动文件聚类

1. 确定源目录。已知同一连载被拆成几份，或同一稿件同时保留原稿和合并稿时，先按任务确定哪些文件参加聚类。默认以单个文件为单位。
2. 先加 `--dry-run` 盘点文件、文本分段数和跳过项。正式运行会把可用正文和独立图片发给硅基流动。仅处理本次任务指定的文件。用运行环境中的 `SILICONFLOW_API_KEY`，避免把密钥写进命令参数、脚本或报告。
3. 运行脚本。指定了簇数就传 `--clusters`。自由粗分时先采用脚本默认值，再看各簇代表和边界文件。需要改簇数时沿用输出目录，复用缓存。
4. 查阅 `clusters.json`。读每簇的代表原文或图片给簇命名。优先复查簇间相似度差值小的文件、单文件簇、跳过项，以及图文混合时是否主要按媒介分开。用户要求主题归并时，对照同簇原文逐条核对重复观点和独有信息，再整理。相似度用于定位候选，具体条目以原文为准。

## 运行

需要 Python 3.10 或以上。完整解压到任意目录后，用本 `SKILL.md` 所在目录定位脚本和依赖清单。用同一个 Python 安装依赖和执行脚本。示例中的 `<技能目录>` 替换为实际目录，`资料` 和 `聚类结果` 相对于命令的当前工作目录，也可传绝对路径。

```text
python -m pip install -r "<技能目录>/scripts/requirements.txt"
python "<技能目录>/scripts/cluster_files.py" "资料" --output "聚类结果" --dry-run
python "<技能目录>/scripts/cluster_files.py" "资料" --output "聚类结果" --clusters 8
```

- 支持 UTF-8 或 GB18030 文本（TXT、MD、CSV、TSV、JSON、JSONL）、DOCX 正文和表格、有文字层的 PDF、独立 PNG、JPEG 和 WebP。扫描 PDF 先另行做 OCR，文档中的内嵌图片可先单独导出。
- 长文分段后按每段字符数加权平均，每份文件只生成一个用于聚类的向量。独立图片直接做视觉嵌入。K-means 在本机运行，默认按文件数选 1–8 簇。余弦轮廓系数用于辅助同一批数据的复查。
- 输出目录保存 `clusters.json` 和 `embeddings.sqlite3`。报告记录相对路径、每簇代表文件、余弦相似度、与最相近的其他簇的相似度差值、差值最小的 10 个文件和跳过原因。源文件保持原位。
- 直接检查接口时查阅[硅基流动嵌入 API](https://docs.siliconflow.cn/docs/api/embeddings-post)。脚本使用中国站接口和 `Qwen/Qwen3-VL-Embedding-8B`。
