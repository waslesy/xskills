---
name: promptopt-lab
description: 用 PromptOpt Lab 比较离散提示词优化算法，或用用户提供的评分器评估提示词模块组合。
---

需要 Python 3.10 或以上。完整解压后，以本文件所在目录定位 `promptopt.py`。保持原工作目录，传入脚本的绝对路径。用户提供的相对配置、评分器和输出路径由当前工作目录解析。

- 快速验证可运行 `python "<技能目录>/promptopt.py" optimize --demo --out "实验结果"`，其中 `<技能目录>` 为本文件所在的实际目录。该命令使用随包的配置和模拟评分。
- 实际优化时运行 `optimize --config <配置文件> --scorer <评分器.py> --out <输出目录>`，使用用户提供的评分逻辑。接入方式见同目录的 `README.md` 和 `scorer_template.py`。
- 用 `benchmark` 运行合成基准。需要曲线图时，在执行脚本的同一个 Python 环境里安装 `matplotlib`。
