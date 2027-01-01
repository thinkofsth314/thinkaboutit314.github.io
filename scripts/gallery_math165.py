"""Generate an offline class browser using training images only."""
import argparse
import base64
import csv
import io
import sys
from html import escape
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))
from mathassistant.taxonomy import get_classes
from mathassistant.expression import TEX
parser = argparse.ArgumentParser()
parser.add_argument("--profile",default="math165",choices=("math165","math170"))
profile = parser.parse_args().profile
symbols = get_classes(profile)
base_size = 165 if profile=="math170" else 90
DATA = ROOT / "data/processed" / profile
groups = {"lower":"小写字母", "upper":"大写字母", "function":"函数", "geometry":"几何", "delimiter":"括号与竖线", "punctuation":"标点", "analysis":"微积分与连乘", "greek":"希腊字母", "sets":"集合与数集", "logic":"逻辑与箭头",
          "operation":"运算", "relation":"关系", "base":"原有 90 类"}
with (DATA / "class_counts.csv").open(encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))
with np.load(DATA / "dataset.npz") as d:
    x, y = d["train_images"], d["train_labels"]

page = """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>数迹 · 165 类手写符号图册</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f3f5f5;color:#132b3b;font:15px/1.6 "Segoe UI","Microsoft YaHei",sans-serif}
main{width:min(1160px,94%);margin:36px auto}h1{font-size:clamp(24px,4vw,36px);margin:6px 0}
small,a{color:#126859}p,footer{color:#54656d}header{display:flex;flex-wrap:wrap;gap:9px;align-items:center;background:#f3f5f5;position:sticky;top:0;padding:14px 0;border-bottom:1px solid #cedbdd}
input,select,button{padding:10px 12px;border:1px solid #bccdcc;border-radius:8px;background:white;font:inherit;color:inherit}
input{flex:auto;min-width:170px}button{cursor:pointer}button:hover{background:#deeeeb}
section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,315px),1fr));gap:14px;margin-top:14px}
article{background:white;border:1px solid #dce5e5;border-radius:12px;padding:16px 19px}
b{font:33px "Cambria Math",serif;margin-right:12px}strong{font-size:17px}
em{font:14px "Segoe UI",sans-serif;color:#187565;float:right;margin-top:8px}
img{display:block;width:100%;max-width:360px;margin:10px 0}code{color:#617684;overflow-wrap:anywhere}
aside{font-size:13px;color:#586b73}footer{margin:30px 0}output{font-weight:600} [hidden]{display:none}
</style><main><small>MATHSCRIBE　 /　 MATH165</small>
<h1>手写数学符号图册</h1>
<p>每类展示 6 张训练样本。按中文名、符号、类别键或 LaTeX 搜索。标注“原有”的类别沿用原来的编号。</p>
<header><input id="query" placeholder="例如 ∂、空集、alpha" aria-label="搜索符号">
<select id="group" aria-label="类别"><option value="">全部类别</option><option value="new">只看新增</option>"""
for key, name in groups.items():
    page += f'<option value="{key}">{name}</option>'
page += """</select><button id="reset">重置</button><output></output></header><section>"""
for r in sorted(rows, key=lambda s: (profile=="math165" and s["label"]!="e", int(s["index"])<base_size, int(s["index"]))):
    i = int(r["index"])
    symbol=symbols[i]
    r["zh"]=symbol.zh
    r["hasy_labels"]=TEX[symbol.key]
    r["group"]=symbol.group
    if symbol.group=="latin":
        r["group"]="lower" if symbol.key.islower() else "upper"
    idx = np.flatnonzero(y == i)
    strip = np.hstack(255-x[idx[np.linspace(0, len(idx)-1, 6, dtype=int)]])
    buf = io.BytesIO()
    Image.fromarray(strip).save(buf, "PNG")
    data = base64.b64encode(buf.getvalue()).decode()
    group = "base" if i < base_size else r["group"]
    search = escape(" ".join(r[k] for k in ("label","display","zh","hasy_labels"))+" "+groups[group])
    page += f"""<article data-group="{group}" data-n="{r['total']}" data-search="{search}">
<em>{r['total']} 张</em><b>{escape(r['display'])}</b><strong>{escape(r['zh'])}</strong>
<aside>{groups[group]}　·　{r['label']}</aside>
<img alt="{r['label']} 训练样本" src="data:image/png;base64,{data}">
<aside>训练 {r['train']}　验证 {r['val']}　测试 {r['test']}</aside>
<code>{escape(r['hasy_labels']) or '—'}</code></article>"""
page += """</section><footer>图中使用项目的 28 × 28 像素训练输入，反色为白底方便查看。包含 <a href="https://www.nist.gov/itl/products-and-services/emnist-dataset">EMNIST ByClass</a>、MathScribe hand23、<a href="https://www.kaggle.com/datasets/xainano/handwrittenmathsymbols">Xai Nano 手写数学数据</a> 和
Martin Thoma 的 <a href="https://doi.org/10.5281/zenodo.259444">HASYv2</a>（ODbL）。
仅供本地课程实验，原库含限研究用途的 CROHME 衍生样本。<a href="https://arxiv.org/abs/1701.08380">数据论文</a></footer></main>
<script>
const q=document.querySelector('input'),g=document.querySelector('select');
function filter(){
 let count=0,n=0;
 for(const card of document.querySelectorAll('article')){
  const item=card.dataset;
  card.hidden=!((/^[a-zA-Z]$/.test(q.value.trim())?card.querySelector('b').textContent===q.value.trim():item.search.toLowerCase().includes(q.value.trim().toLowerCase()))&&
    (!g.value||(g.value==='new'?item.group!=='base':item.group===g.value)));
  if(!card.hidden){count++;n+=Number(item.n)}
 }
 document.querySelector('output').textContent=count+' 类 · '+n.toLocaleString('en-US')+' 张';
}
q.oninput=g.onchange=filter;
document.querySelector('button').onclick=()=>{q.value=g.value='';filter();q.focus()};
filter();
</script></html>"""
if profile=="math170":
    page = page.replace("165 类手写", "170 类手写").replace("MATH165","MATH170").replace("原有 90 类","原有 165 类")
(ROOT/"docs"/(profile+".html")).write_text(page, encoding="utf-8")
