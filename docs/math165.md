# MathScribe · 165 类手写数学输入

> 这里记录早期训练阶段。演示请按[首页](../README.md)使用随附的 math170 模型。复跑旧版需要先准备对应数据和权重。

在项目根目录打开 PowerShell，运行 `..\venv\Scripts\python.exe app.py --profile math165`。打开终端给出的本机地址。启动时不传参数会优先使用权重齐全的 math170，其次是 math165。原来的 90 类仍可用 `--profile math90` 启动。

## 试写

- 点「试写 eˣ」或「试写 e²ˣ」，示例会把坐标送入实际模型。自己写时，先在两条虚线间写 e，右上方缩小写 x 或 2x。符号之间留空，再点「识别整行」。如果笔画靠得很近，可以每写完一个符号就点「加入为一个符号」。
- 点下面的符号，查看单符号模型前三个候选。可用校对区的快捷按钮切换大小写、乘号和字母 x 等，也能在下拉框里选其他类别。手动选择优先于自动判断。
- sin、cos、tan、log、lim 有整词训练样本。把这些函数作为一个输入时，要写完整词再点「加入为一个符号」。把函数名分开写时，按小写字母依次输入，排版器把识别出的连续字母组合为函数名。例如 l 和 n 后接 x 会输出 `\ln x`。ln 并非独立图像类别。连续同名字母也可能是变量相乘，请核对输出。
- 识别范围为单行及一层上下标。根号、分式的二维嵌套和公式求解未实现。形状接近的 0/O/o、1/I/l/|、x/X/×/χ、e/ε、逗号和撇号可能混淆。整行分割依赖横向空隙，不适用于连笔的多个字符。

## 新增 75 类

| 类别 | 新内容 |
|---|---|
| 拉丁字母 | a–w、A–Z，原类已有 x、y、z |
| 括号与标点 | ( ) [ ] { } 竖线、逗号、撇号、省略号 |
| 运算和关系 | / ! % ∘ ⋅ ← ∠ ∖ |
| 希腊字母 | ν χ ι |
| 函数或极限 | sin、cos、tan、log、lim |

样本图册（本机生成文件）　[每类数量](../data/processed/math165/class_counts.csv)　[留出评估](../artifacts/evaluation/math165/summary.md)

## 数据与复现

原 90 类索引、图片与划分保持不变。新增样本经 28×28 规范化后对像素散列去重，排除冲突样本。共 77,601 张，其中训练 56,553 张、验证 11,486 张、留出测试 9,562 张。小写 e 有 943 张，训练 664、验证 140、测试 139。训练集、验证集和测试集的规范图像素散列互不重叠。未逐张核对，不能排除近重复或相同书写者。

- [EMNIST ByClass](https://www.nist.gov/itl/products-and-services/emnist-dataset) 使用 [Kaggle 镜像](https://www.kaggle.com/datasets/crawford/emnist) 的 emnist-byclass-train.csv（data/raw/math165/byclass.zip），按类别抽取训练源中的样本，按行列转置还原方向，再在本项目内划分。未使用官方测试文件。
- [HASYv2](https://doi.org/10.5281/zenodo.259444) 使用已有 data/raw/hasyv2/kaggle.zip，按第一折留出测试部分。作者 Martin Thoma，见[数据论文](https://arxiv.org/abs/1701.08380)。
- [Xai Nano 手写数学符号数据](https://www.kaggle.com/datasets/xainano/handwrittenmathsymbols) 使用 data/raw/math165/xai.zip 内 data.rar 的相关类别，首次处理用 WinRAR 自带的 UnRAR 生成 selected.zip 缓存。原始数据源自 CROHME，延用项目已有的研究用途限制。请保留出处，不直接公开分发混合数据库。

下面的命令用于在已有 math90 数据和权重上复现实验，日常启动无需执行。训练会更新 math165 的权重。先复制原来的卷积或全连接特征和前 90 个输出节点的参数，新增输出行随机初始化。三个模型均对全部 165 类微调 7 轮，输出层初始学习率为其他层的 3 倍，按验证准确率保存最佳轮次。

```powershell
$py = "..\venv\Scripts\python.exe"
& $py scripts\prepare_math165.py
& $py scripts\gallery_math165.py
& $py scripts\train.py --profile math165 --experiment all --from-math90 --epochs 7 --batch-size 256 --threads 8 --seed 42 --lr 0.0008 --channels-last
& $py scripts\evaluate.py --profile math165
& $py scripts\evaluate_expressions.py --profile math165
& $py -m unittest discover -s tests
```

单符号评估与整式评估分开报告。[整式诊断](../artifacts/evaluation/expressions165/summary.json) 采用 20 个模板，每个模板随机组合 10 次。使用带标签的单符号验证图、模拟位置及给定的符号框，不衡量整行自动切分或真人整式手写表现。
