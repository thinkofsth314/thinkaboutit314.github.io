# MathScribe · 170 类

当前运行步骤见[项目首页](../README.md)，新的[整行手写评测](handwriting.md)包含切分、纠错与上下标。以下记录聚焦单符号扩类阶段。

运行 `..\venv\Scripts\python.exe app.py --profile math170`。旧版仍可通过 `--profile math165` 和 `--profile math90` 启动。手写方法见 [165 类版说明](math165.md)。查看样本（本机生成文件）。

在表达式页点「试写 ln x」或手写小写 l、n、x 后点「识别整行」。工作台结合 l 的竖笔、基线与 n 的视觉候选，处理常见的 1、逗号、ι 等误读，还会尝试拆分部分连笔写法。输出 LaTeX 为 `\ln x`。校对区的 ln 可替换合成一格的笔画，属于公式编辑选项，没有增加分类器类别。连笔和数字 1 仍可能混淆，建议给字母留一点空隙，手动改选优先。

这次只追加五个类别。图像来自已有的 [HASYv2](https://doi.org/10.5281/zenodo.259444) 存档，沿用原项目的署名、使用范围和第一折测试边界。每类最多保留 500 张，去除与旧数据重复的规范图及跨标签冲突。原 165 类数据、划分、模型文件保持不变。新数据合计 79,216 张，训练 57,763 张、验证 11,728 张、测试 9,725 张。

| 符号 | LaTeX | 总量 | SmallCNN 留出测试正确数 |
|---|---|---:|---:|
| ∄ | `\nexists` | 312 | 32/32 |
| ∓ | `\mp` | 115 | 12/12 |
| ≅ | `\cong` | 500 | 49/50 |
| ∋ | `\ni` | 489 | 49/49 |
| ⊈ | `\nsubseteq` | 199 | 19/20 |

固定已有网络参数和旧输出行，在各自的特征上训练五个新增输出。验证选轮使用原类准确率的 90% 加新类宏平均召回率的 10%。[单符号评估](../artifacts/evaluation/math170/summary.md)中 SmallCNN 准确率 88.05%，小写 e 正确 126/139 张。旧类从 8,409/9,562 变为 8,402/9,562，因为新类别也参与预测。新增测试样本少，尤其是 ∓，不能由此推断日常手写都能认对。

默认表达式使用两个 CNN 概率平均。[组合验证](../artifacts/evaluation/expressions170/summary.json)在已知边界框和模拟布局下正确 157/200，不能替代真人整行测试。

## 复现

以下命令依赖已有 math165 数据、三套权重和 HASYv2 镜像。日常使用无需重训。

```powershell
$py = "..\venv\Scripts\python.exe"
& $py scripts\prepare_math170.py
& $py scripts\train_math170.py
& $py scripts\evaluate.py --profile math170
& $py scripts\evaluate_expressions.py --profile math170
& $py scripts\gallery_math165.py --profile math170
& $py -m unittest discover -s tests
```
