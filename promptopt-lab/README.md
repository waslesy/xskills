# PromptOpt Lab — 离散黑箱提示词优化实验工具

这是一个**可运行的数学研究原型**，并非自动评分产品。它实现“模块开关 → 评分 → 修改 → 比较”与已知全局最优的合成基准测试。默认无网络请求、无 API Key、无需深度学习框架。

## 核心模型

- 状态：`m ∈ {0,1}^n`，每位表示一个预定义模块是否启用。
- 质量：`Q(m) ∈ [0,1]`，由评分器给出。本项目暂假设它确定、可重复。
- 每步变化：`ΔQ = Q(m') - Q(m)`；模块间距用汉明距离表示。
- 预算：`B` 为**不同状态的首次评分次数**（缓存命中不计）；初始状态也占一次。
- 目标：在预算内最大化**已评估过的最佳** `Q`；如开启成本权重，则最大化 `Q - λ·cost`。
- 评价指标：最终最佳质量、合成函数上的已知全局最优差距、成功率、质量–预算曲线。

## 安装及运行

需要 Python 3.10 或以上。把示例中的 `<技能目录>` 替换为 `promptopt.py` 所在的实际目录，可从任意工作目录运行。显式传入的相对配置、评分器和输出路径均以当前工作目录为基准。生成图片需要 `matplotlib`（否则仍输出 CSV）。

```bash
python -m pip install matplotlib
python "<技能目录>/promptopt.py" benchmark --n 8 --budget 60 --trials 20 --out results
```

会生成 `benchmark_trials.csv`、`benchmark_curves.csv`、四张独立曲线图 `additive.png`、`synergy.png`、`conflict.png`、`rugged.png`。其中 additive/ synergy/ conflict/ rugged 分别是加性、强协同、负交互和有多个局部最优的合成质量函数；请勿将模拟评分当作真实 Prompt 实验。

优化实际文本：

```bash
python "<技能目录>/promptopt.py" optimize --config "<技能目录>/prompt_config.json" --scorer "<技能目录>/scorer_template.py" --algorithm joint --budget 40 --out real_out
```

先编辑 `scorer_template.py` 中 `evaluate(prompt,bits)` 接入你已有评分系统；原模板会明确报 `NotImplementedError`，不会伪造评分。想先验证流程，加 `--demo`，自动加载随包的 `prompt_config.json` 和 `sample_scorer.py`，这是**模拟评分器**：

```bash
python "<技能目录>/promptopt.py" optimize --demo --algorithm joint --budget 40 --out demo_out
```

输出：`best_prompt.txt`、`result.json`、`evaluations.csv`。

如评分器返回真实 Token 成本，可启用加权目标（注意 λ 单位为**质量分/Token**）：

```bash
python "<技能目录>/promptopt.py" optimize --config "<技能目录>/prompt_config.json" --scorer "my_scorer.py" --algorithm joint --cost-weight 0.0001 --out real_out
```

## 算法定义

| 算法名 | 定义 | 特点 |
| --- | --- | --- |
| `greedy` | 每轮测试全部单比特邻居，选最大改进 | 最优单步改进，可能局部最优 |
| `coordinate` | 顺序测试单比特，找到正收益立刻接受 | 省查询，依赖修改顺序 |
| `joint` | 搜索汉明半径 `≤k` 的邻居，选最大改进 | 可跳出 1-bit 局部最优；查询成本高 |
| `probgrad` | 在各模块独立 Bernoulli 随机化的多重线性延拓上进行**随机配对差分**梯度上升 | 梯度为条件离散差分的期望，探针消耗评分预算 |
| `anneal` | 随机提案并按温度概率接受退步 | 有一定跳出局部最优能力，无普适保证 |

**数学关系**：设 `M_i ~ Bernoulli(p_i)` 相互独立，`F(p)=E[Q(M)]`，则

`∂F/∂p_i = E_{M_-i}[ Q(1,M_-i) - Q(0,M_-i) ]`。

`probgrad` 每轮采样其余模块的一种状态，对同一背景分别查询 `m_i=0/1`，差作为坐标偏导的无偏估计；参数投影在 `[ε,1-ε]` 以保留探索。由于评价是确定性并缓存，相同状态无需重新调用评分器。**这不是对原始文本直接求导**。

## 边界条件

1. 模块数为 `n` 时，候选总数 `2^n`。基准测试为 `n ≤ 18` 的合成函数穷举出全局最优，作为算法的离线对照；穷举**不计入**算法预算，因为只有合成函数才知道真实值。真实文本优化没有这种免费真值。
2. 预算定义为不同候选的唯一评分数；真实场景如果评分有随机噪声、需要重复采样，则必须改用逐次调用计费和估计置信区间，当前代码不适用。
3. 模块编辑目前只有开关（0/1），并不直接完成任意文本替换、重排、拆分等。完整文本编辑空间应把状态作为 Prompt，把可行编辑作为边，并为各边提供候选生成器。
4. 允许 `n` 很大，但真实黑箱实验的搜索效率受预算和模块交互结构制约；没有算法保证在任意 `Q` 上有限预算找到全局最优。
5. 质量和 Token 成本的加权目标是标量化方案；严格 Pareto 最优需要多目标搜索扩展。

## 可检验的理论性质

- 有限状态空间 + 严格改善 + 无额外预算限制：`greedy` / `coordinate` 终止于 **1-bit 局部最优**；`joint` 终止于 **k-bit 局部最优**。
- 多重线性延拓逐坐标仿射，因此其全局最优值可以由某个二值顶点取得，但随机梯度法仍可能受局部最优限制。
- 单模块一阶差分可以因其他模块状态而改变，二阶交互用 `Q(1,1)-Q(1,0)-Q(0,1)+Q(0,0)` 计算；算法优劣依赖交互结构。
- 缓存允许利用历史评测，但不同算法尝试的邻居与候选生成机制不同，等预算性能应比较**整条 best-so-far 曲线**而非只看最终是否停止。

## 运行单元测试

```bash
python -m unittest discover -s "<技能目录>/tests" -v
```
