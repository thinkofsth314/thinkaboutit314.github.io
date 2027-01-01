# 数迹 MathScribe

## 手写数学表达式识别与校对

**摘要**　整理数学笔记时，一行写好的公式往往还得用键盘重新输入。我们做了一个本地网页工具，让使用者在画板上写公式，检查识别结果，改好后复制 LaTeX。固定分类模型后，我们改进了笔画切分、符号选择和上下标判断。在预留的 100 条手写短式中，第一次就整行认对的数量从 28 条增加到 41 条。剩下的错误说明，用户仍需要检查结果。

### 1　项目简介与问题定义

在纸上写 `x² + 2x + 1`，两个 2 写法相似，位置却决定了它们的含义。第一个 2 在 x 的右上方，表示平方。第二个 2 和 x 并排，表示系数。要把这行笔迹转成公式，程序得先分清哪些笔画属于同一个符号，再认出符号并判断它的位置。

![手写多项式的七个分格和第七格的三个候选](assets/board-polynomial.png)

*图 1　多项式分成 7 格。末格的原始首选是竖线（57.5%），系统结合前面的加号选了数字 1（24.6%）。*

### 使用方式

从左到右写完一行，点击“识别整行”，就能看到公式预览。若有错误，点选对应的格子，改符号或调整上下标，再复制 `x^{2}+2x+1`。单符号页面也支持上传图片，比较四个模型的判断。

系统覆盖 170 类符号，支持常见函数和一层上下标，每行最多 36 个识别单元。多行推导、复杂分式、根号覆盖范围和嵌套上下标还需要手动排版。系统只负责转写，不检查等式是否成立。

<!-- page -->

## 2　系统设计

### 分格

前端用 Gradio 搭建，画板用 JavaScript 记录笔迹。从按下鼠标到松开，画板会记下一串坐标。点击识别后，浏览器把坐标交给本机的 Python 后端。分格模块先看各笔在水平方向上重叠多少，把可能属于同一字符的笔画分到一格。

碰到边界模糊的地方，程序会多试一种分法。例如手写 k 时，竖线可能离右边两笔稍远。系统会让模型分别看单独的两部分和合起来的字形，再根据候选分数、笔画间距和相对高度决定是否合并。

### 候选校对　大写 X 排第一，为什么选了小写 x？

![手写 ln x 的末格候选依次是大写 X、乘号和小写 x](assets/board-logarithm.png)

*图 2　手写 ln x。最后一格的三个候选依次是大写 X（46.9%）、乘号（34.1%）和小写 x（16.3%）。*

单看最后两笔，模型最倾向于大写 X。结合整行看，乘号右边没有可以相乘的对象，而前面的 ln 需要一个参数。遇到这种写在行末、大小写又不明显的交叉笔画，程序会优先选小写 x。数学上 `ln X` 同样成立，因此界面保留原始候选，让用户决定大小写。

如果 `ln` 后第一候选是 `<`，规则更谨慎。只有 x 排在前三、得分至少 15%，且比 `<` 低不超过 20 个百分点，系统才会考虑改选 x。这些阈值由我们设定，用户手动选过的符号保持不变。

**怎样判断上下标？** 程序把当前符号和前一个正文符号作比较，量出中心高度差、字高比例和水平间距。位置模型用这三个量判断正文、上标或下标。它用 18,000 对模拟位置训练，在另 3,000 对模拟位置上的准确率为 99.07%。这个数字只反映给定边界后的位置判断。最终结果由浏览器用 MathML 排版，同时生成 LaTeX。若自动判断有误，用户选定的符号和位置优先。

<!-- page -->

## 3　数据集与模型方法

### 3.1　收集不同来源的手写数据

初版整理了 23 类手写符号，包括数字 0 到 9 和加、减、乘、除等运算符。为了输入数学笔记中常见的希腊字母、大小写字母、自然常数 e 和关系符号，我们分阶段扩充了类别。下表每行都是当时的完整版本，各行的样本数不能相加。

| 阶段 | 主要新增内容 | 训练图 | 验证图 | 测试图 | 合计 |
|:--|:--|--:|--:|--:|--:|
| 23 类 | 基础符号和补充笔迹 | 8,164 | 1,741 | 1,771 | 11,676 |
| 90 类 | HASYv2 数学符号 | 33,563 | 6,821 | 5,173 | 45,557 |
| 165 类 | EMNIST 字母及其他符号 | 56,553 | 11,486 | 9,562 | 77,601 |
| **170 类** | ∄、∓、≅、∋、⊈ | **57,763** | **11,728** | **9,725** | **79,216** |

*表 1　训练集用来调整模型参数，验证集用来选模型，测试集留到最后计分。*

不同来源的图片有深色底、浅色底和透明底。程序先分离笔迹，裁去空白，保持长宽比，把最长边缩放到 20 像素，再放到 28 × 28 的黑底画布中央。这样既留下了边距，也能保住细长符号的形状。

HASYv2 的训练和测试样本来自第一折相应的分组。EMNIST 只使用训练源，抽取字母后重新划分。我们按处理后的像素检查重复图。这个步骤能找出完全相同的图片，仍可能漏掉稍有变化的重复样本，也无法保证训练集与测试集的书写者互不重叠。

### 3.2　比较三种读图方法

- **全连接网络（MLP）** 把 784 个像素排成一列，经过 512 和 256 个单元的两层网络，给出各类分数。
- **卷积网络（SmallCNN）** 用 3 × 3 的小窗口在图上寻找短横、弧线和交叉点等特征。
- **AugCNN** 沿用同一卷积结构，训练时再随机旋转、平移、缩放、错切或擦除一小块图像。

三组模型都用 PyTorch 训练，每批 256 张，使用 AdamW 优化器和交叉熵损失。90 类阶段训练 14 轮，初始学习率 0.001。扩充到 165 类后，沿用原来的参数再训练 7 轮。最后保留已有的 165 类参数，只训练新增的 5 类输出，训练 18 轮。

### 3.3　用真人笔迹继续训练模型

我们用 MathWriting 的 19,593 张手写符号图继续训练 SmallCNN，得到 InkCNN。其中 3,895 张已有单符号标签，另外 15,698 张由程序把公式笔画分组，再按顺序与答案配对。即使分组数量正确，也可能把某一笔分给了旁边的字，因此这部分标签可能有误。

微调共 8 轮，初始学习率为 0.00055。每轮混入 32,000 张原训练图，并让模型多看几次容易混淆的字符。我们用两套验证集准确率的平均值选出最终模型。

<!-- page -->

## 4　实验结果与分析

### 4.1　先在相同的单符号测试集上比较

给模型一张已经裁好的图片，只要排名第一的答案正确，就算认对。三个基础模型使用相同的 9,725 张测试图。为了避免样本多的符号主导结论，我们也报告宏平均 F1，它把每一类的查准率和查全率合成 F1，再对 170 类取平均。

| 模型 | 参数量 | 准确率 | 宏平均 F1 | 错分图数 | 单图耗时中位数 |
|:--|--:|--:|--:|--:|--:|
| MLP | 576,938 | 81.26% | 0.8015 | 1,822 | 0.139 ms |
| **SmallCNN** | 160,970 | **88.05%** | **0.8751** | **1,162** | 1.272 ms |
| AugCNN | 160,970 | 84.44% | 0.8379 | 1,513 | 1.337 ms |

*表 2　同一台电脑上用 CPU 逐张推理，耗时包含概率计算，不含网页操作和整行切分。*

SmallCNN 比 MLP 少错了 660 张，参数量也更少。AugCNN 与 SmallCNN 结构相同，但在这批测试图上低了 3.61 个百分点。这次采用的图像变换没有带来预期收益。最常见的错误仍与大小写有关，例如 SmallCNN 有 38 次把大写 O 认成小写 o。

### 4.2　默认模型选择 InkCNN

| 比较对象 | SmallCNN | InkCNN | 微调后的变化 |
|:--|--:|--:|--:|
| 原单符号测试集，9,725 张 | 88.05% | 85.75% | 下降 2.30 个百分点 |
| 新手写验证集，793 张 | 59.14% | 78.44% | 提高 19.30 个百分点 |

*表 3　两行使用不同的图片。第二行参与选模型，只能作为选择画板默认模型的依据。*

![同一个手写 e 在四个模型上的实际输出](assets/models.png)

画板更接近第二组输入，所以默认使用 InkCNN，同时保留其他模型。InkCNN 在原测试集上有 97.41% 的图片能在前三个候选中找到正确答案。这也是界面保留三个候选的原因。

*图 3　同一个手写 e，三个模型选了 e，AugCNN 却以 92.0% 的分数选了希腊字母 ρ。单次高分仍可能出错。*

<!-- page -->

## 4.3　整行识别的改进

### 一笔分错，后面的模型就看不到完整的字母

原式是 `y = kˣ`。旧版把 k 的竖笔当成 1，把右边两笔当成小于号，拼成 `y = 1<x`。合并笔画后，模型看到了完整的 k，右上角的 x 也回到了指数位置。

![旧规则把 k 拆成 1 和小于号](assets/before.png) ![新规则把 k 合并并保留指数 x](assets/after.png)

*图 4　同一条 MathWriting 公开笔迹。左图切出 5 格，右图切出 4 格。两次采用相同的 InkCNN 权重。*

### 用同一批题检验改动

我们从 MathWriting 的训练分区另外留出 100 条短式，每条含 3 至 6 个可见符号，排除了已有样本编号和重复题式。这批题在规则确定后才用于测试。下表的盲测成绩只代表这批题，书写者可能与其他分组重叠。

计算**整行全对率**时，只看第一次自动输出。符号、先后顺序、大小写和上下标都正确才算一条，忽略空格和常见函数的排版差异。手动改好的答案不计分。

| 评测分组 | 题数 | 原规则 | 只改切分 | 再改上下文和位置 |
|:--|--:|--:|--:|--:|
| **新题盲测** | **100** | **28** | **33** | **41** |
| 旧题回测 | 100 | 40 | 41 | 45 |
| 原验证组 | 60 | 24 | 26 | 38 |
| 新开发组 | 60 | 16 | 18 | 32 |

*表 4　各列为整行正确的条数。验证组和开发组参与过方案选择，主要结论看新题盲测。*

逐条核对后，原先认对的 28 条都保留了。改切分多认对 5 条，包括图 4 的 k。接着调整上下文和位置，又多认对 8 条，例如 `P(x)` 恢复为 `P(X)`。两步共提高 13 个百分点，最终的 41% 仍低于我们设定的 50% 目标。

<!-- page -->

## 4.4　使用组员写的纸面公式测试

我们挑选 10 道常用公式，重复手写后收集了 50 页 PDF 和 20 张 PNG。去掉一张重复图，得到 69 张有效图片。这批图片没有用来训练模型或调整识别规则。

静态图片没有落笔顺序。我们用离线脚本读入可见像素，把相连的墨迹分组，再把小点和附近的竖笔配对。两版算法共用同一套分格结果，评分程序在推理完成后才读取答案。

| 手写内容 | 有效图片 | 原来认对 | 改进后认对 | 改进后全对率 |
|:--|--:|--:|--:|--:|
| 2 + 3 | 6 | 6 | 6 | 100.00% |
| x + 1 | 7 | 6 | 6 | 85.71% |
| a − b | 7 | 7 | 7 | 100.00% |
| 2x + 1 | 7 | 2 | 3 | 42.86% |
| **x² + 1** | 7 | **0** | **4** | **57.14%** |
| a₁ + b₁ | 7 | 6 | 6 | 85.71% |
| ln x | 7 | 0 | 0 | 0.00% |
| eˣ | 7 | 7 | 7 | 100.00% |
| sin x | 7 | 0 | 0 | 0.00% |
| x² + 2x + 1 | 7 | 4 | 5 | 71.43% |
| **合计** | **69** | **38** | **44** | **63.77%** |

*表 5　每张图片只计一次。合计用 44 除以 69，按有效图片数计算。*

### 哪些题改好了，哪些还没解决？

同一批图片中，整行全对率从 55.07% 提高到 63.77%，多认对 6 张。其中 4 张来自 `x² + 1`。但 `ln x` 和 `sin x` 各有 7 张，没有一张整行全对。另有 8 张图片只错在末尾的数字 1，常被认成右括号、逗号或竖线。

回看图 2，容易让人以为 `ln x` 的难点在最后的 x。逐格检查却发现，**7 张图片的 x 都选对了，错的全是第一个字母 l**。它有 4 次被认成左括号、2 次被认成竖线、1 次被认成逗号。仅改善 x 和乘号的区分，解决不了这些错误。

这批测试反复使用了 10 道固定题，公开盲测使用的是带轨迹的新题。两组题目和输入方式都不同，不能把 41% 和 63.77% 当成同一次优化的前后成绩。

<!-- page -->

## 5　总结与改进

### 5.1　离正确答案还有多远？

数迹已经能完成手写输入、自动分格、识别、逐格校对和 LaTeX 导出。使用时，错一个字母和漏掉半行公式的修改成本相差很大，但整行全对率会把它们都记为错误。因此，我们又把 100 条盲测输出逐条与参考答案比较。

把公式拆成 LaTeX 标记，每插入、删除或替换一个标记计一步。比如把 `P(x)` 中的 x 换成 X 只需一步。三种方案的最少修改步数之和从 193 降到 176，最后降到 163。这个指标衡量文本差距，实际操作可能一次点击就改动多个标记。

![100 条盲测公式中，41 条全对，21 条相差一步，16 条相差两步，22 条相差至少三步](assets/edits.svg)

*图 5　按最终版与答案之间的最少修改步数分组。每条短式只计入一组，共 100 条。*

在剩下的 59 条错题中，21 条只差一个标记，适合优先检查局部候选。按格数统计，有 23 条的输出格数与目标字符数不同，提示需要检查切分。这两种统计会重叠，不能相加。即使格数相同，也可能分错笔画。

### 5.2　为什么给定边界后成绩更高？

我们另用单符号验证图拼成 200 条模拟公式，事先给出每个符号的边界。920 个符号中，类别认对 871 个，位置判对 908 个，最终有 157 条整行正确。这个实验跳过了真实笔画分格，输入难度也变了，因此不能把 78.5% 与盲测的差值全部归因于切分。

### 5.3　接下来可能的优化

**优先处理函数名和形近符号。** 在 `CO(X)` 这道题中，新版改对了大写 X，仍把字母 O 写成数字 0。另一个例子是 `Y=AX+b` 被写成 `Y=Ax+b`。下一轮可在容易混淆的格子旁突出候选，让用户确认，避免强行统一大小写。

**减少错误切分。** 对竖笔和邻近短笔画，保留两种分格方案供比较。可以在旧题上检查原先正确的 k 和比较符是否被误改，再到未用过的新题上测整行全对率。

**用新书写者验证效果。** 让未参与训练的人书写新题，同时保留轨迹和静态图。在相同题目上比较两种输入，记录首次全对率、校对次数和耗时，才能判断逐格修改是否比重新输入更省时间。

<!-- page -->

## 附录 / 项目信息

### A　代码、模型和复现实验

[数迹 MathScribe 代码与运行说明](https://github.com/thinkofsth314/thinkaboutit314.github.io/tree/mathscribe)　[下载代码和模型](https://github.com/thinkofsth314/thinkaboutit314.github.io/archive/refs/heads/mathscribe.zip)

`https://github.com/thinkofsth314/thinkaboutit314.github.io/tree/mathscribe`

实验代码见 `mathscribe` 分支的[版本 7f4ef2e](https://github.com/thinkofsth314/thinkaboutit314.github.io/tree/7f4ef2eb74fe7e44ace2f601e4477bb9f2dab0f2)。仓库提供源码、模型和公开测试笔迹。完整训练库与组员原图未公开，数据准备和训练步骤见 README。

使用 Windows、Python 3.14.7、PyTorch 2.15.0 CPU 和 Gradio 6.33.1。解压后在含 `app.py` 和 `requirements.txt` 的目录打开 PowerShell，逐行运行。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py --profile math170
```

按终端提示打开本机网址。在同一目录另开终端，运行下方命令复核表 4 的盲测。预期全对条数依次为 28、33、41。完整复测单符号准确率另需原始数据。

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_ink.py --split blind
```

### B　生成式 AI 工具使用说明

我们使用 OpenAI Codex 辅助编写数据处理、模型训练、网页交互和评测代码，排查启动错误，整理图表和报告。组员提供手写样本，公开盲测使用 MathWriting 的真人笔迹。

**运行复核。** 从公开代码分支加载 4 个模型，重新识别 100 条短式，逐题核对三种方案的输出。统计组员图片时剔除 1 张重复图，将图片测试和笔画轨迹测试分开报告。

**人工检查与修改。** 组员在画板上试写公式，用实际操作截图替换了初稿中的示例，修改了使用说明与模型对比的表述，并按开发过程核对了各阶段分工。图 2 的候选顺序和分数按新截图更新。

### C　成员分工与实际贡献

| 姓名 | 学号 | 具体职责和实际完成的工作 | 贡献比例 |
|:--|:--|:--|--:|
| ［姓名］ | ［学号］ | **数据扩充、训练与评测。** 将 23 类扩充到 170 类，统一标签、清洗去重、划分 79,216 张图并记录来源。训练并比较 MLP、SmallCNN 和 AugCNN，微调 InkCNN。改进笔画切分、上下文校对和上下标判断，完成盲测、静态图测试与错例分析。 | **50%** |
| ［姓名］ | ［学号］ | **开发环境、初版网站与报告。** 搭建 Python 环境并配置依赖，整理和提供初版 23 类手写符号数据及项目文件。用 Gradio 搭建第一版网站，实现单符号输入与结果展示。整理实验结果并撰写课程报告初稿。 | **50%** |
| **合计** | | | **100%** |

<!-- page -->

## 附录 / 参考资料与数据来源

### D　训练和评测数据

**[1] 初始符号库。** 早期 23 类使用课程项目已有的手写符号及补充数据。早期实验脚本另记录了 Sagyam Thapa 的 [Handwritten Math Symbols](https://www.kaggle.com/datasets/sagyamthapa/handwritten-math-symbols)。该脚本记录的数据集许可为 GPL 2。原有样本与补充来源的对应关系以[数据准备记录](https://github.com/thinkofsth314/thinkaboutit314.github.io/blob/mathscribe/docs/hand23.md)为准。初始库的完整授权范围尚待核实，未随代码分发。

**[2] HASYv2。** Martin Thoma，[The HASYv2 Dataset](https://arxiv.org/abs/1701.08380)，2017。[原始数据记录](https://doi.org/10.5281/zenodo.259444)及[项目使用的镜像](https://www.kaggle.com/datasets/guru001/hasyv2)。项目从中选择数学符号并合并同义标签。数据库采用 [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)，本项目采用自定划分，不采用官方十折成绩。

**[3] EMNIST ByClass。** G. Cohen 等，EMNIST: Extending MNIST to Handwritten Letters，IJCNN，2017。[NIST 数据说明](https://www.nist.gov/itl/products-and-services/emnist-dataset)与[使用的镜像](https://www.kaggle.com/datasets/crawford/emnist)。项目只从训练源抽取字母，按本项目划分重新分组，未使用官方测试文件。获取与使用遵循 NIST 和数据页面的条款。

**[4] CROHME 衍生数据。** Xai Nano，[Handwritten Math Symbols Dataset](https://www.kaggle.com/datasets/xainano/handwrittenmathsymbols)。项目选取部分符号，按研究用途用于非商业课程实验。未在公开仓库重新分发原始压缩包或混合训练库。

**[5] MathWriting。** Google LLC，[MathWriting 2024](https://github.com/google-research/google-research/tree/master/mathwriting)。用于手写微调与整行评测，笔迹数据采用 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)。本项目对原始记录作筛选、分组与等比重放，保留来源和样本编号。图 4 对应 `54f3257a30483b28`，笔迹及其改编展示沿用相同许可。[评测子集说明](https://github.com/thinkofsth314/thinkaboutit314.github.io/blob/mathscribe/data/benchmarks/mathwriting/NOTICE-final.txt)

### E　框架与图表依据

- [PyTorch](https://github.com/pytorch/pytorch/blob/main/LICENSE) 负责训练和推理，采用 BSD 风格许可。[Gradio](https://github.com/gradio-app/gradio/blob/main/LICENSE) 负责网页交互，采用 Apache 2.0。
- [NumPy](https://numpy.org/doc/stable/license.html) 和 [SciPy](https://github.com/scipy/scipy/blob/main/LICENSE.txt) 用于数值计算与静态图处理，采用 BSD 风格许可。[Pillow](https://pillow.readthedocs.io/en/stable/about.html#license) 用于读取与处理图片，采用 HPND 许可。静态 PDF 评测另用 [Poppler](https://poppler.freedesktop.org/) 的 pdftoppm 渲染页面。
- 图 1 至图 4 来自项目实际运行界面。表 1 至表 3 依据[数据统计](https://github.com/thinkofsth314/thinkaboutit314.github.io/blob/mathscribe/docs/math170.md)、[单符号测试](https://github.com/thinkofsth314/thinkaboutit314.github.io/blob/mathscribe/artifacts/evaluation/math170/summary.md)和[手写微调记录](https://github.com/thinkofsth314/thinkaboutit314.github.io/blob/mathscribe/docs/ink170.md)整理。
- 表 4 和图 5 使用[公开整行评测记录](https://github.com/thinkofsth314/thinkaboutit314.github.io/tree/mathscribe/artifacts/evaluation/final170)。表 5 依据[静态图片分题统计](https://github.com/thinkofsth314/thinkaboutit314.github.io/blob/mathscribe/artifacts/evaluation/static170/by_question.csv)，只公开分题汇总。

### F　系统实现与实验记录

前端的 [画板脚本](https://github.com/thinkofsth314/thinkaboutit314.github.io/blob/mathscribe/src/mathassistant/assets/expression.js) 把笔画送入 [整行识别程序](https://github.com/thinkofsth314/thinkaboutit314.github.io/blob/mathscribe/src/mathassistant/expression.py)。[边界检查](https://github.com/thinkofsth314/thinkaboutit314.github.io/blob/mathscribe/src/mathassistant/pen_refine.py) 比较笔画的拆分与合并方案，[上下文校对](https://github.com/thinkofsth314/thinkaboutit314.github.io/blob/mathscribe/src/mathassistant/context.py) 处理形近符号，[位置模型](https://github.com/thinkofsth314/thinkaboutit314.github.io/blob/mathscribe/src/mathassistant/relation.py) 区分正文和上下标。

初始训练配置见 [训练脚本](https://github.com/thinkofsth314/thinkaboutit314.github.io/blob/mathscribe/scripts/train.py)，微调过程见 [InkCNN 训练日志](https://github.com/thinkofsth314/thinkaboutit314.github.io/blob/mathscribe/artifacts/training/ink170_history.json)。模拟布局的 200 条结果见 [已知边界实验](https://github.com/thinkofsth314/thinkaboutit314.github.io/blob/mathscribe/artifacts/evaluation/expressions170/summary.json)。
