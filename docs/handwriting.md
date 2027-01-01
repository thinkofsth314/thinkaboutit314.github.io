# 真人整行手写评测 · 原版双 CNN

本文记录原版实验。后续 InkCNN 的 100 条新题与 20 条旧题回测见[手写微调实验](ink170.md)。

[打开笔迹和结果对照页](../artifacts/evaluation/handwriting170/review.html) · [回到首页](../README.md)

## 最后验收

固定新版代码后，另抽取 20 条此前未用于调试的真人整式，比较同一模型权重、同一笔迹的首次输出。旧版全对 3 条，新版全对 5 条。20 条样本中，2 条始终正确，3 条改对，1 条改错，14 条仍不完全正确。样本量小，不能推断日常手写的稳定准确率。

| 目标 | 旧版 | 新版 | 观察 |
|---|---|---|---|
| `d_{e}(x_{e})` | `d_{e}\alpha\partial` | `d_{e}(x_{e})` | 旧版把 6 个符号切成 4 格，新版分开了括号及下标 |
| `W=PIt` | `W=P\pi` | `W=PIt` | 大写 I 与小写 t 得以分开 |
| `(13)2` | `(1g2` | `(13)2` | 右括号和数字分开 |
| `I_{A}=I_{B}` | `I_{A}=I_{B}` | `I_{ld}=I_{B}` | 退步。下标 A 被拆成两格，可分组写入或手动删除多余格并改选 |
| `-(r+1)` | `-(\gamma+1)` | `-(\gamma+1)` | 切分格数正确，字母 r 和希腊字母仍会混淆 |

## 实验边界

原始笔迹来自 [Google LLC 发布的 MathWriting 2024](https://github.com/google-research/google-research/tree/master/mathwriting)，[数据说明](https://github.com/google-research/google-research/blob/master/mathwriting/archive_readme.md)定义了真人来源字段和规范标签。按 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) 使用。随附的 [80 条子集](../data/benchmarks/mathwriting/ink80.zip) 重新分组并保留原始 InkML 与 ID。对照页将原始笔画等比缩放为 SVG，依同一许可提供。没有小组成员手写的现场采集数据，也没有虚构书写者身份。本文的基线模型没有使用 MathWriting 训练或微调。后续 InkCNN 使用单独划分的笔迹。

1. 只收录 `inkCreationMethod=human` 的完整轨迹，保持先后顺序、相对位置与长宽比。单次缩放至 1100×300 画板内，整式最多宽 960、高 130。模型仅接收笔画坐标和整行切分开关。不会输入标准答案、字符数、真值边框或人工改选。
2. 默认双 CNN 概率平均，运行与界面相同的 `decode`。每条只记录第一次识别。单符号分类、笔画切分、位置判断及上下文规则都会影响结果。
3. 对照 `normalizedLabel`，忽略空格和常见函数的直立体命令差异，例如 `ln x` 与 `\ln x` 等价。保留大小写、符号次序、上下标和分组，整行全同才记对。编辑距离统计规范标记的插入、删除、替换总数，含上下标分组标记，越低越好。
4. 旧版用本轮改动前的 `expression.py` 与相同的权重重跑。表中的改善涵盖切分、位置和上下文多处修改，不能归功于某一条规则。两版的逐条记录在 [before](../artifacts/evaluation/handwriting170/before/) 和[当前评测目录](../artifacts/evaluation/handwriting170/)。

## 分组及抽样

| 组别 | 用途 | 旧版全对 | 新版全对 | 总编辑距离变化 |
|---|---|---:|---:|---:|
| [final](../artifacts/evaluation/handwriting170/final.json) | 最终验收 | 3/20 | 5/20 | 74 → 61 |
| [short](../artifacts/evaluation/handwriting170/short.json) | 选定的课堂短式，参与调试 | 2/20 | 10/20 | 59 → 24 |
| [test](../artifacts/evaluation/handwriting170/test.json) | 官方样例中的较难公式，已查看错例 | 0/20 | 1/20 | 161 → 95 |
| [holdout](../artifacts/evaluation/handwriting170/holdout.json) | 首次验收，后转作回归测试 | 3/20 | 4/20 | 63 → 45 |

- `test` 从[官方节选](https://storage.googleapis.com/mathwriting_data/mathwriting-2024-excerpt.tgz)的 test 分区选择。去除包含根式、嵌套或超出词表的表达式，按可见符号数及样本 ID 升序取前 20 条。结果只代表该子集。
- 其余三组来自[原始归档](https://storage.googleapis.com/mathwriting_data/mathwriting-2024.tgz)前 112 MiB 内可完整读取的 10,175 个 train 样本。train 是原始数据集标记，本轮基线未用该分区训练。`short` 按题型预选 20 个标签。其余候选为 3–6 个可见字符的简式，限英文字母、数字、小数点、基础四则、括号、比较符及单字符上下标，含至少两个字母或数字和至少一个运算、关系、上下标或括号标记。去除已选标签，同标签取字典序最小 ID。
- `holdout` 从当时 89 个候选 ID 升序列表用 `random.Random(42).sample(ids, 20)` 抽取。中间版在该组从 3 条降至 2 条，详见[初次验收快照](../artifacts/evaluation/handwriting170/initial_check.json)。分析后增加相触笔画的合并复核，修复 `H=0.40` 和 `cos²z`。所以本组改作回归测试。`final` 用相同抽样方法从剩余 69 个候选另抽 20 条。四组 ID 和规范标签互不重叠，未验证书写者互斥。
- 课程设计表里的十道固定题适合现场试写。此处用公开整式笔迹代替现场采集，不能把它描述成“两位组员各写十条”。`ln` 后的 `<` 与 `x` 接近分数等场景另用[可控候选测试](../tests/test_formula_context.py)覆盖，不计入真人准确率。

## 复测

在项目根目录、已装好依赖的 Python 环境运行 `python scripts/evaluate_handwriting.py`。加 `--split all` 可重跑四组。若要保留现有 JSON，可指定 `--out artifacts/evaluation/recheck`。对照页为本次实测快照，重跑后的数值以 JSON 为准。
