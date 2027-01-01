# 整式识别的最后一轮优化

[逐题对照页](../artifacts/evaluation/final170/review.html) · [规则实现](../src/mathassistant/pen_refine.py) · [上轮微调](ink170.md)

## 结果

保持 170 类、InkCNN 权重、画板缩放、标注和评测程序一致。每道题仅输入原笔画，比较首次预测。对比时忽略空格和常用函数的直立体命令差异，保留大小写、符号顺序和上下标。下表为整行全对的条数，不能当作单符号准确率。

| 分组 | 题数 | 上一版 | 仅改切分 | 切分、上下文与位置共同优化 |
|---|---:|---:|---:|---:|
| 新盲测 | 100 | 28 | 33 | **41** |
| 旧题回测 | 100 | 40 | 41 | **45** |
| 原验证组 | 60 | 24 | 26 | 38 |
| 新开发组 | 60 | 16 | 18 | 32 |

新盲测中，13 条由错变对，原先正确的 28 条都保留，59 条仍有误。按 LaTeX 标记计算的总编辑距离从 193 降到 176，再降到 163。输出格数与目标可见字符数不同的题从 29 条减至 23 条。格数一致仍可能切错位置。旧题回测的编辑距离分别为 186、168、160。开发组参与过调整，评估新题表现请看盲测组。

## 修改内容

1. **笔画边界**。沿用水平重叠分组，再对邻近的笔画组和可能粘在正文右侧的上下标构造候选。同一批送入已有 CNN，按相对位置、候选类别和置信度判断是否拆分或合并。只改新输入的自动切分结果。单次调整最多消耗两个相邻组，每组只采用一种调整。
2. **候选校对**。参考字母大小写、比较符、相邻数字和括号。新增的字符替换只从原前三个候选中选，保留原始分数。用户手选的符号或手动指定的位置优先。
3. **位置判断**。根据相邻字母的高度、底边及左侧数字判断短字母是否在正文，避免把乘在系数后的字母误判成下标。保留同一列真正的上标和下标。

| 新盲测目标 | 上一版 | 最终输出 | 观察 |
|---|---|---|---|
| `y=k^{x}` | `y=1<x` | `y=k^{x}` | 识别多笔画字母和右上角指数 |
| `x_{1}=1` | `x_{1}=竖线` | `x_{1}=1` | 结合等号与数字候选恢复末尾的 1 |
| `P(X)` | `P(x)` | `P(X)` | 大写候选与周围字母相符 |
| `Y=AX+b` | `Y=Ax+b` | `Y=Ax+b` | 同一式子混用大小写仍可能选错 |
| `CO(X)` | `C0(x)` | `C0(X)` | 修正了大小写，仍把字母 O 当成数字 0 |

新盲测全对率为 41%，低于 50% 的优化目标。短式之外的整页书写、嵌套上下标和二维分式不在本轮测试范围内。演示时可以先展示真实输出，再点选错格校对。

## 数据与复现

新增 160 条选自 [Google LLC 的 MathWriting 2024](https://github.com/google-research/google-research/tree/master/mathwriting) 真人笔迹，原始分区为 train。按 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) 提供[原始 InkML 子集](../data/benchmarks/mathwriting/final_round.zip)和笔迹 SVG 对照页，保留样本 ID。[来源与许可](../data/benchmarks/mathwriting/NOTICE-final.txt)

延续上轮短式筛选条件，限 3–6 个可见字符，排除上轮公式缓存与全部旧题的 ID 和规范标签，同时排除公开单符号的原公式 ID。对 295 种新标签各保留最小 ID，按 ID 排序后用种子 8541 抽取。前 100 条单独封存至算法确定，后 60 条用于开发。这是项目自划的测试组，不能当作官方测试成绩，也无法保证不同组的书写者完全互斥。

在项目根目录使用已装依赖的 Python 运行。复测只需要随附的权重与笔迹。三种方案在脚本中分别叫 `ink`、`ink_split`、`ink_final`。网页默认选用「InkCNN · 整式优化」，也可选「InkCNN」使用原方案。

```powershell
python -m unittest discover -s tests
python scripts/evaluate_ink.py --split final
python scripts/review_ink.py --final
```

若要重新抽样，先依据[上轮步骤](ink170.md)准备 176 MiB 归档前缀及原始缓存。再获取接下来的 112 MiB，并使用[抽样脚本](../scripts/prepare_final.py)校验两个片段并重建子集。

```powershell
curl.exe -fL -r 184549376-301989887 https://storage.googleapis.com/mathwriting_data/mathwriting-2024.tgz -o mathwriting-tail.gzpart
python scripts/prepare_final.py mathwriting-prefix.tgz mathwriting-tail.gzpart
```
