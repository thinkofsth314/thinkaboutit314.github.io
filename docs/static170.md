# 静态图片补充实验

[分题统计](../artifacts/evaluation/static170/by_question.csv) · [返回项目](../README.md)

输入为白底黑字的单行公式，PDF 每页一题，另有编号 PNG 文件。50 页加 20 张图，按灰度像素和尺寸去重后共 69 张。仅测试 10 道固定题的重复书写，未用于微调或选择规则。两组规则使用同一组连通区域，不读取 PDF 文本。分数按首次输出整行匹配计算，保留符号顺序、大小写和上下标。

| 实验 | 原规则 | 完整规则 |
|---|---:|---:|
| PDF 图片 | 28 / 50 | 31 / 50 |
| ZIP 中去重后的 PNG | 10 / 19 | 13 / 19 |
| 合计 | 38 / 69 | 44 / 69 |

本批次的 `ln x` 与 `sin x` 各 7 张都没能整行认对。以 `ln x` 为例，末尾的 x 全部正确，首字母 l 有 4 次被认成左括号、2 次被认成竖线、1 次被认成逗号。静态图缺少书写轨迹，依赖落笔顺序和笔画几何的功能受限。

## 使用自己的图片复测

本实验使用[离线图片推理](../scripts/infer_static.py)与[独立评分](../scripts/grade_static.py)。组员笔迹未获公开授权，仓库只附分题统计。可用自己的匿名材料验证流程。要复核公开的 100 条笔迹盲测，直接按[项目说明](../README.md)运行即可，无需本节的附加依赖。

在项目根目录下创建 `local-inputs/`，放入一页一式的 `pages.pdf` 和含 `1.png`、`2.png` 等数字文件名的 `scans.zip`。另备 UTF-8 编码的 `labels.csv`，列名为 `id,question,target`。编号从 `PDF-01` 或 `ZIP-01` 起，数字按页码或 PNG 文件名补足两位。每个输入都要有一行标签，重复图也要标注，题号使用整数，答案用 LaTeX 书写。例如一个只有一页的 PDF 加一张 PNG 对应以下两行记录。

```csv
id,question,target
PDF-01,1,x+1
ZIP-01,2,\ln x
```

需要另装 SciPy，并将 Poppler 的 `pdftoppm` 加入 PATH。在 PowerShell 中执行以下命令。推理阶段仅接收图像，评分阶段才读取标准答案。输出目录含输入的裁剪图，请保留在本地。

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install scipy
& $py scripts/infer_static.py --project . --pdf local-inputs/pages.pdf --zip local-inputs/scans.zip --out artifacts/static-local
& $py scripts/grade_static.py --predictions artifacts/static-local/predictions.json --labels local-inputs/labels.csv --out artifacts/static-local
```

自备题目时以整行分数为准，评分脚本中的文字错误分类仅针对原实验的题型。
