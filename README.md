# 数迹 MathScribe

在浏览器画板上手写一行数学式，检查每个符号和上下标，复制 LaTeX。这个《人工智能导论》课程项目使用 PyTorch 和 Gradio，支持 170 类数学符号、常见函数和一层上下标。

**[下载课程项目 ZIP（含演示模型和复测权重）](https://github.com/thinkofsth314/thinkaboutit314.github.io/archive/refs/heads/mathscribe.zip)** · [网页入口代码](app.py) · [识别与切分](src/mathassistant/expression.py) · [训练脚本](scripts/train.py) · [盲测报告](docs/final170.md)

## 快速运行

1. 下载上面的 ZIP 并完整解压，或用 `git clone --single-branch --branch mathscribe https://github.com/thinkofsth314/thinkaboutit314.github.io.git MathScribe` 获取项目。代码在 `mathscribe` 分支，默认分支用于个人网站。
2. 在 VS Code 选择「文件 → 打开文件夹」，打开**同时包含 `app.py` 和 `requirements.txt`** 的那一层。选择「终端 → 新建终端」，使用 PowerShell。
3. 在 Windows 上安装 Python 后，首次运行时依次执行下面三行。测试环境为 Python 3.14.7、PyTorch 2.15.0 CPU、Gradio 6.33.1。安装依赖需要联网，演示不需要另下训练集或重新训练。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py --profile math170
```

以后只需在同一目录执行最后一行。程序启动后，在这台电脑的浏览器中打开终端显示的地址，通常为 `http://127.0.0.1:7860/`。保持终端运行，按 Ctrl+C 停止。若端口已占用，在启动命令后加 `--port 7861`。

**遇到找不到文件的提示**　如果终端提示找不到 `app.py` 或 `requirements.txt`，先用 `Get-Location`、`Get-ChildItem` 检查当前目录，进入解压后的项目子目录再执行。模型位于 `models_math170/` 和 `models_math170_ink/`。演示使用 4 组 170 类权重。另附 `models_math165/` 的 3 组基线权重，供测试对比扩充类别前后的参数。

## 一分钟演示

1. 打开「表达式识别」，写 `ln x`、`eˣ` 或 `x²+2x+1`。正文写在两条虚线之间，符号间留空，指数缩小写在右上方。点击「识别整行」。
2. 预览下方每格对应一个识别单元。点选该格，查看前三个原始候选和分数。上下文调整会显示原字符和建议字符，手动选择优先。也能手动指定正文、上标或下标。
3. 连笔导致切分错误时，撤销后每写一个符号点一次「加入为一个符号」。最后复制 LaTeX。试写按钮提供固定笔画，模型仍会实时预测。
4. 切换到「单符号识别」，画一个 `e` 或上传一张单符号图，比较四个模型的输出。新版画板直接传递笔画坐标，支持撤销、重做和清空。保存的测试卡位于 `artifacts/test_runs`，不随代码包提供。

暂限单行、最多 36 个识别单元。多层分式、根号作用范围、嵌套上下标、整页照片和自动解题均超出当前范围。

## 模型与规则

- **输入与分类**　[画板与切分](src/mathassistant/expression.py) 按笔画重叠程度分组，图像居中为 28×28 灰度图。整行默认使用「InkCNN · 整式优化」，[二次检查](src/mathassistant/pen_refine.py) 会比较可疑边界两侧分开与合并的预测。选「InkCNN」可使用上一版规则。切换方案保留现有符号格，比较自动切分时请先选方案再试写。
- **上下文校对**　[规则模块](src/mathassistant/context.py) 处理 `x` 与 `×`、函数参数、成对括号、短横和竖线等。`ln` 由字母组合。紧接 `ln`、`log`、`sin`、`cos` 或 `tan` 时，若首选为 `<`，`x` 位列前三、分数至少 15% 且与首选相差不超过 20 个百分点，系统优先选 `x`。`x<2`、`ln x<2` 中的比较符号保留。InkCNN 模式也会参考候选分数和后续参数，处理 `s1n x`、`c0s x` 等混淆。阈值是启发式设置。
- **位置与输出**　[位置模型](src/mathassistant/relation.py) 用相对高度、间距和中心偏移预测正文或上下标。浏览器渲染 MathML，同时提供 LaTeX。原始候选分数只描述单格图像，无法表示整行正确率。

## 实验结果

原版三个模型共用 79,216 张规范图，按训练 57,763 张、验证 11,728 张、测试 9,725 张划分。规范图去重不能保证书写者完全互斥。详见[单符号评测](artifacts/evaluation/math170/summary.md)。

| 模型 | 训练配置 | 单符号测试准确率 | Macro-F1 |
|---|---|---:|---:|
| MLP | 展平后全连接 | 81.26% | 0.8015 |
| SmallCNN | 卷积、批归一化与池化 | **88.05%** | **0.8751** |
| AugCNN | 卷积网络加随机变换和擦除 | 84.44% | 0.8379 |

**最后一轮整式测试**　在新留出的 100 条 MathWriting 真人短式上，同一份 InkCNN 权重使用原规则认对 28 条，仅改切分认对 33 条，完整优化后认对 **41 条**。只输入整行笔迹，首次输出的符号、顺序和上下标须全部匹配。测试限于 3–6 个可见字符的短式，仍需人工校对。[结果与局限](docs/final170.md) · [逐题对照](artifacts/evaluation/final170/review.html)

**旧题回测**　上一轮的 100 条短式上，双 CNN 认对 16 条，InkCNN 与初始规则认对 35 条，上一版画板认对 40 条，本轮优化认对 45 条。两组题分开报告。

**单符号微调**　InkCNN 继承 SmallCNN，增加 19,593 张真人笔迹训练图，其中 15,698 张来自自动对齐。793 张手写单符号验证图的准确率从 59.14% 提高到 78.44%。原 9,725 张单符号测试图上的准确率降到 85.75%，Macro-F1 为 0.8514。保留三个原模型供切换。

[上轮微调与复现方法](docs/ink170.md) · [微调前后逐题对比](artifacts/evaluation/ink170/review.html) · [早期 20 题实验](docs/handwriting.md)

**模拟布局**　200 个由单符号验证图组成的样例中，157 个整式完全匹配。此实验已给定分割框，跳过实际笔画切分。与真人实测分开报告。

**组员静态图片补充测试**　同一组 10 道题反复手写，去重后共 69 张。原规则整行认对 38 张，改进后认对 44 张（63.77%）。图片没有笔画顺序，题目范围也不同，结果与上面的轨迹盲测分开报告。见[分题汇总](artifacts/evaluation/static170/by_question.csv)和[静态评测方法](docs/static170.md)。组员原图和个人笔迹记录不公开。

## 运行测试

从项目根目录打开 PowerShell。每次新开终端，先定义 `$py`。只复核 100 条新题时运行下面两行。预期三组整行全对数依次为 **28、33、41**。结果另写到 `artifacts/local-check`。

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py scripts\evaluate_ink.py --split blind --out artifacts/local-check
```

进一步运行单元测试和各批次评测时，沿用同一终端中的 `$py`。部分测试需要历史模型或原始训练集，缺少时会跳过。评测脚本默认更新相应目录的结果文件。

```powershell
& $py -m unittest discover -s tests
& $py scripts\evaluate_ink.py --split final
& $py scripts\review_ink.py --final
& $py scripts\evaluate_handwriting.py
& $py scripts\evaluate_handwriting.py --split all
& $py scripts\evaluate_ink.py --split unseen --models ensemble ink_base ink
```

`--split final` 复测最后一轮四个分组，结果放在 `artifacts/evaluation/final170`。`--split unseen` 默认复测上轮实验，保存到 `artifacts/evaluation/ink170`。`evaluate_handwriting.py` 保留早期评测，结果放在 `artifacts/evaluation/handwriting170`。代码包附公开笔迹子集、训练好的模型和历史评测，不含私有测试卡及受限混合训练库。缺少训练数据时，依赖原数据库的检查会跳过。

## 复现训练与单符号评估

已有本机数据及权重时，只复核指标可运行以下命令。重新训练会更新对应的模型文件，建议在副本中进行。

```powershell
& $py scripts\evaluate.py --profile math170
& $py scripts\evaluate_expressions.py --profile math170
```

从原始数据开始时，按以下顺序准备。完整复训需要课程原始 23 类数据及合法取得的第三方数据。若缺原库，可直接使用随附权重复现实测。

1. 将原 23 类目录交给 `prepare_hand23.py`。数据源说明见[早期实验](docs/hand23.md)。[HASYv2](https://doi.org/10.5281/zenodo.259444) 由 `prepare_math90.py --download` 获取并校验。
2. 按 [165 类说明](docs/math165.md) 将 EMNIST ByClass 的 CSV 压缩包与 Xai Nano 数据分别放到 `data/raw/math165/byclass.zip`、`data/raw/math165/xai.zip`。首次提取需要 UnRAR。按来源条款使用 CROHME 衍生数据，勿随代码公开上传混合库。
3. 沿用 [90 类划分](docs/math90.md) 训练三个基础模型，再扩展至 165 类微调 7 轮，最后固定原参数，只训练 5 个新增输出 18 轮。各阶段用验证集选轮，保留测试集做评估。

```powershell
& $py scripts\prepare_hand23.py --input "$HOME\Desktop\hand_written_data\dataset"
& $py scripts\prepare_math90.py --download
& $py scripts\train.py --profile math90 --experiment mlp --epochs 14 --batch-size 256 --threads 4 --seed 42
& $py scripts\train.py --profile math90 --experiment cnn --epochs 14 --batch-size 256 --threads 8 --seed 42 --channels-last
& $py scripts\train.py --profile math90 --experiment cnn_aug --epochs 14 --batch-size 256 --threads 8 --seed 42 --channels-last
& $py scripts\prepare_math165.py
& $py scripts\train.py --profile math165 --experiment all --from-math90 --epochs 7 --batch-size 256 --threads 8 --seed 42 --lr 0.0008 --channels-last
& $py scripts\prepare_math170.py
& $py scripts\train_math170.py
& $py scripts\evaluate.py --profile math170
```

从这三组基线继续训练 InkCNN 的步骤、公开笔迹文件下载方式及数据划分见[手写微调说明](docs/ink170.md)。完整复训还需要课程原始数据及各来源授权的数据。仅使用仓库内的权重和公开测试子集，即可启动应用和复测整行识别。

## 数据署名与课程说明

[Google LLC 的 MathWriting 2024](https://github.com/google-research/google-research/tree/master/mathwriting) 真人笔迹用于 InkCNN 微调和分组评测。原版三模型和位置模型没有使用这批笔迹训练。子集按 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) 提供，保留原始 ID 和标注，详见[盲测子集说明](data/benchmarks/mathwriting/NOTICE-final.txt)、[新增子集说明](data/benchmarks/mathwriting/NOTICE-ink.txt)和[原子集说明](data/benchmarks/mathwriting/NOTICE.txt)。单符号训练来源、类别和限制见 [math90](docs/math90.md)、[math165](docs/math165.md)、[math170](docs/math170.md)。

本项目使用 OpenAI Codex 协助数据处理、代码编写、测试、错误分析与文档整理。
