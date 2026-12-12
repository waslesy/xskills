# xskills

个人和朋友自用的 skill 合集。

平时刷到、想到、觉得「这玩意儿可能好用」的东西，就顺手攒在这里；真用起来顺手就留下，不好用就改或者扔掉。不是产品，也不追求完整和规范，有的打磨过，有的只是半成品。

## 收录

| Skill | 用途 | 来源 |
| --- | --- | --- |
| [ios-ui-design](ios-ui-design/SKILL.md) | 移动 App 单屏 UI 的设计与实现：克制色阶、精确排版、单文件可交互 HTML，交付前带读图自检清单 | — |
| [cluster-files-siliconflow](cluster-files-siliconflow/SKILL.md) | 用硅基流动的 Qwen3-VL-Embedding 按主题聚类本地文档、帖子、截图和图片：归档前盘点、文件夹语义粗分、同簇主题归并 | 自写 |
| [decompose-preset](decompose-preset/SKILL.md) | 把一份 SillyTavern 预设粗拆成原文和编排索引，再由模型据原预设精修 Prompt | 自写 |
| [prompt-writing-guide](prompt-writing-guide/SKILL.md) | 随包十几份中文资料：提示词入门、预设与世界书、量化评估、CoT 与破限原理，起草和审阅提示词时按需查阅 | 自写 |
| [promptopt-lab](promptopt-lab/SKILL.md) | 离散黑箱提示词优化的实验原型：模块开关 → 评分 → 修改 → 比较，附已知全局最优的合成基准与曲线 | 自写 |
| [tokenizerhub](tokenizerhub/SKILL.md) | 统计 UTF-8 文本的 token 数、横向比较不同分词器，或比较 Prompt 改前改后的长度；另附可离线双击使用的单文件网页 | 自写 |

## 怎么用

- **导入**：把对应目录整个丢进 skills 目录（Claude / Codex 等的 `skills/`，或 Kelivo「设置 → 技能」导入），靠 `SKILL.md` 的 frontmatter 触发
- **临时用**：不导入，直接把 `SKILL.md` 正文当提示词贴给模型

## 说明

- 内容多为日常推测和踩坑记录，未逐条严格验证；好用与否看具体场景
- 标注「自写」的由我自己编写，其余为收集整理
- tokenizerhub 这里是源码副本，没带 155MB 的词表缓存（`local-resources/`）。双击 `TokenizerHub.html` 的离线用法不受影响；用 CLI 时先跑 `python main.py --prepare` 联网准备词表
- 欢迎改，改坏了算自己的
