# 数迹 MathScribe · 90 类手写符号

> 这里记录早期训练阶段。演示请按[首页](../README.md)使用随附的 math170 模型。复跑旧版需要先准备对应数据和权重。

在项目根目录打开 PowerShell。使用本机项目上一级的虚拟环境。

```powershell
..\venv\Scripts\python.exe app.py --profile math90
```

本次新增独立的 `math90`，保留原先的 `hand23`、三套旧权重和 230 张手绘测试图。新配置已训练 MLP、SmallCNN 和 AugCNN。[表达式工作台](expressions.md) 使用这些单符号模型并单独判断空间关系。

## 数据与标签

按符号浏览训练样本（本机生成文件） · [每类数量及原始标签](../data/processed/math90/class_counts.csv) · [新增类别映射](../src/mathassistant/math90.csv)

| 样本来源 | 训练 | 验证 | 测试 | 合计 |
|---|---:|---:|---:|---:|
| 原 hand23 | 8,164 | 1,741 | 1,771 | 11,676 |
| HASYv2 | 25,399 | 5,080 | 3,402 | 33,881 |
| math90 | 33,563 | 6,821 | 5,173 | 45,557 |

原 23 类在每个划分的开头，标签编号 0–22 不变。新增样本中 31,595 张属于新类别，2,286 张补充原有 21 类。小数点与等号沿用原库。项目原先的 full25 目标均已覆盖，训练时用 math90 的标签顺序。

| 新增类别 | 符号 |
|---|---|
| 分析与连乘 | ∂ ∞ ∇ ∮ ∏ |
| 希腊字母 | α β γ δ ε ζ η θ κ λ μ ξ ρ σ τ φ ψ ω Γ Δ Φ Ω |
| 数集与集合 | ℕ ℤ ℚ ℝ ℂ ∈ ∉ ⊂ ⊆ ⊃ ⊇ ∪ ∩ ∅ |
| 逻辑与箭头 | ∀ ∃ ¬ ∧ ∨ → ⇒ ⇔ ↦ ↔ ∴ ∵ |
| 比较与关系 | &lt; &gt; ≤ ≥ ≠ ≈ ≡ ∼ ∝ ⊥ ∥ |
| 运算 | ± ⊕ ⊗ |

- 同义写法合并为一类，例如 ε 与 ϵ、θ 与 ϑ、≤ 与 ⩽。manifest.csv 记录原标签、来源、原文件散列、规范图散列与划分内下标。原库的 add、mul 等目录名以原标签保留，训练使用 plus、times 等统一键。
- 从镜像根目录读取 168,233 条带标签记录，忽略重复的 hasyv2 子目录。按映射选中 92,700 条，按白底黑字提取墨迹，使用项目同一裁剪和缩放逻辑，得到 28×28 灰度图。
- 按规范图像素去重，排除同类副本 233 张、跨标签冲突 70 张。为减小数量失衡，新增类最多取 500 张，原类最多增补 150 张，另有 58,516 张未抽入，保留在原压缩包。抽样种子 42。各类数量见 class_counts.csv，尤其要注意小于号 114 张、大于号 101 张、因为号 198 张。
- HASYv2 的测试样本只来自官方 fold-1 的测试部分，每类上限的 10% 留给测试。其余从 fold-1 训练部分取样，其中约 1/6 作验证。原库沿用已有划分。未发现规范后像素完全相同的样本跨集。未逐张人工审核，不能排除近重复。作者说明 16925 是多个匿名用户共用的编号，不能据此证明书写者互斥。本实验不等同于 HASYv2 官方 10 折评测。

## 复现与评估

```powershell
$py = "..\venv\Scripts\python.exe"
& $py scripts\prepare_math90.py --download
& $py scripts\gallery_math90.py
& $py -m unittest discover -s tests
& $py scripts\train.py --profile math90 --experiment mlp --epochs 14 --batch-size 256 --threads 4 --seed 42
& $py scripts\train.py --profile math90 --experiment cnn --epochs 14 --batch-size 256 --threads 8 --seed 42 --channels-last
& $py scripts\train.py --profile math90 --experiment cnn_aug --epochs 14 --batch-size 256 --threads 8 --seed 42 --channels-last
& $py scripts\evaluate.py --profile math90
```

准备脚本依赖现有的 data/processed/hand23。仅当 data/raw/hasyv2/kaggle.zip 缺失时才下载，校验 SHA-256 后读取，无需解压。重新构建会更新 math90 对应输出。训练会更新 models_math90 下对应的权重，评估会更新 artifacts/evaluation/math90。两个卷积模型采用相同的网络、优化器和训练参数，AugCNN 在训练阶段增加随机仿射变换与局部擦除。可选参数 `--channels-last` 调整卷积权重的内存布局以加速本机 CPU 训练，输入和输出格式不变。

在本机 Python 3.14.7、PyTorch 2.15.0 CPU 下，三套权重按验证准确率选取。以下是 5,173 张留出测试图上的结果，详见[评估摘要](../artifacts/evaluation/math90/summary.md)。

| 模型 | 入选轮次 | 验证准确率 | 测试准确率 | 宏平均 F1 | 错分张数 |
|---|---:|---:|---:|---:|---:|
| MLP | 13 | 89.17% | 89.85% | 0.8936 | 525 |
| SmallCNN | 14 | 94.69% | 95.63% | 0.9529 | 226 |
| AugCNN | 14 | 94.22% | 94.88% | 0.9418 | 265 |

此前对 MLP 另取每个新类别在清单中的前 5 张原始验证图，走上传预处理和模型推理，335 张中识别正确 292 张，334 张的模型输入与离线版本完全一致。上传路径会自动判断底色，原始图贴边时可能与白底固定处理不同。请上传原图并留白，避免二次缩放训练数据。

这些数字不代表真人在画板上的成绩。后续优先收集独立手绘数据，覆盖 α/∝、ε/∈、φ/∅、x/× 等容易混淆的组合。分开保管新手绘测试图和训练图。

## 引用与使用范围

新增数据来自 Martin Thoma, [The HASYv2 dataset](https://arxiv.org/abs/1701.08380), 2017，[Zenodo 原始记录](https://doi.org/10.5281/zenodo.259444)，本地使用 [Kaggle 镜像](https://www.kaggle.com/datasets/guru001/hasyv2)。原作者在论文中标注数据库采用 [ODbL](https://opendatacommons.org/licenses/odbl/1-0/)。保留出处，公开使用或再分发前请核对原库、衍生库和图片各自的适用条款。原 hand23 含研究用途的 CROHME 衍生数据，详见项目 README。请勿直接公开打包混合数据。
