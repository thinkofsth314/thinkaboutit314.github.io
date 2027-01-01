# 历史版本 hand23（仅供参考）

> 这里记录早期训练阶段。演示请按[首页](../README.md)使用随附的 math170 模型。复跑旧版需要先准备对应数据和权重。

当前版为 math170。此处保留当时的安装版本、数据和权重说明。

## 原有单符号实验

《人工智能导论》自主选题课程项目：用户在网页画板手写**单个**数字或数学符号，或上传单符号图片，系统用三个模型同时预测，展示主模型 Top-3、置信度、推理耗时、逐类概率对比，并保存本地测试卡。

> 本节记录原有单符号分类实验。表达式工作台另支持画板上一行符号切分和一层上下标，不做公式求解。

## 1. 快速运行

环境：Windows、Python 3.12。项目根目录下执行：

```powershell
python -m pip install torch==2.6.0+cpu --index-url https://download.pytorch.org/whl/cpu
python -m pip install pillow numpy gradio==6.33.1
python app.py --profile hand23 --models-dir models_hand23
```

浏览器访问 `http://127.0.0.1:7860`。终端需保持运行；按 `Ctrl+C` 停止服务。

若没有 `models_hand23` 权重，可先用随附的 `public15` 演示权重验证页面：

```powershell
python app.py --profile public15 --models-dir models
```

## 2. 数据

- 原始数据来自桌面 `hand_written_data\dataset`，由原有16类左右的公开手写数据与补入的积分、求和、π、根号组成，实际为 **23类、12,124张**。
- 类别：`0`–`9`、`add(+)`、`sub(−)`、`mul(×)`、`div(÷)`、`eq(=)`、`dec(.)`、`integral(∫)`、`sum(∑)`、`pi(π)`、`sqrt(√)`、`x`、`y`、`z`。
- [prepare_hand23.py](../scripts/prepare_hand23.py)：只读扫描→坏图检查→内容指纹去重→去重后按类别分层划分，输出到 `data/processed/hand23`。
- `dataset.npz`：训练/验证/测试图像 `uint8 [N,28,28]`，标签 `int64 [N]`。
- 自动审核结果：原始图片12,124张，坏图0，完全重复413组，剔除同类副本448张，保留11,676张；划分 train 8,164 / val 1,741 / test 1,771，无同哈希泄漏。
- 注意：自动去重只能发现字节完全相同的图，报告应说明未做全体人工语义审核，也不保证不存在近重复。

## 3. 三组模型

定义在 [models.py](../src/mathassistant/models.py)，训练见 [train.py](../scripts/train.py)，评估见 [evaluate.py](../scripts/evaluate.py)。

| 实验 | 网络 | 输入/训练策略 | 参数量 |
|---|---|---|---:|
| `mlp` | 两层隐藏层全连接 | 28×28展平成784维，无数据增强 | 537,103 |
| `cnn` | SmallCNN，4个卷积层+BN+池化 | 原始规范图，无增强 | 140,975 |
| `cnn_aug` | 同SmallCNN | 仅训练时随机旋转/错切/平移/缩放/随机擦除 | 140,975 |

复现命令：

```powershell
python scripts\train.py --profile hand23 --experiment all --epochs 24 --seed 42 --output-dir models_hand23
python scripts\evaluate.py --profile hand23 --models-dir models_hand23
```

训练集、验证集、测试集职责：训练集学习参数；验证集选最佳轮次；测试集只在最后评估。最终测试集成绩以 `artifacts/evaluation/hand23/summary.md` 为准，不能拿测试集反复调参。

## 4. Gradio 前端

- [app.py](../app.py)：启动入口，读取 `--profile`、`--models-dir` 等参数。
- [ui.py](../src/mathassistant/ui.py)：页面布局、Sketchpad、上传、模型选择、事件。
- [inference.py](../src/mathassistant/inference.py)：加载权重、真实前向推理、保存测试卡。
- [preprocessing.py](../src/mathassistant/preprocessing.py)：透明画布/深浅背景统一为墨迹图→裁剪→等比缩放20px→28×28居中。
- [rendering.py](../src/mathassistant/rendering.py)：结果 HTML、Top-3 条、三模型卡片和内嵌 SVG 对比柱状图。
- [taxonomy.py](../src/mathassistant/taxonomy.py)：类别、显示符号和标签顺序。

页面每次推理三个模型都会一起预测；单选项只控制哪个模型作为主模型展示大号 Top-3。置信度是 Softmax 概率，不是校准后的正确率保证。


## 5. 手绘真实测试

- 在网页左侧画板亲手画，一次一个符号，保存本地测试卡。
- 已清理并逐张核对 **23类×10张=230张**，记录在 `artifacts/handdrawn_test/labels_draft.csv`，待确认的移出记录在 `artifacts/handdrawn_test/removed_extras.csv`。
- 真值以用户确认和手绘原图为准，模型预测不能当真值。测试集独立于训练/验证/测试划分。
- 已知案例：数字7粗长顶部笔画导致 MLP 以99.1%误判为π，而SmallCNN、AugCNN均正确；求和号第135张三个模型都误判为z。可用于报告失败分析。

## 6. 许可证与 AI 使用声明

- 原手写数据来源与许可按课程材料如实注明；新增四类由公开 CROHME 衍生数据规范化得到，见 `data/raw/crohme_supplement/README.txt`。上游数据限研究用途，课程作业可用，公开仓库前请确认许可，不建议直接提交全部原始第三方数据。
- 本项目在生成式AI助手协助下编写与调试了代码、数据处理和部分文档。提交报告时须如实说明使用了AI工具及用于哪些环节，并由小组成员实际运行、理解和修改关键代码；成员贡献比例按真实情况填写。
