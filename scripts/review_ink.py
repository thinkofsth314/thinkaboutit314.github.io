"""Render a self-contained comparison of measured results with source pen paths."""
import argparse
import json
from html import escape
from collections import Counter

import evaluate_ink as ev

parser=argparse.ArgumentParser()
parser.add_argument("--final",action="store_true",help="Compare the two InkCNN expression pipelines")
final=parser.parse_args().final
out=ev.OUT.with_name("final170") if final else ev.OUT
def strokes(sample):
    lines=sample
    xs,ys=zip(*(xy for line in lines for xy in line))
    x,y=min(xs)-14,min(ys)-14
    w,h=max(xs)-x+14,max(ys)-y+14
    paths=[]
    for line in lines:
        points=' '.join('%d,%d'%tuple(xy) for xy in line+[line[-1]])
        paths.append('<polyline points="'+points+'"/>')
    return f'<svg aria-label="输入笔迹" viewBox="{x} {y} {w} {h}" fill="none" stroke="#162e41" stroke-width="6" stroke-linecap="round" stroke-linejoin="round">'+''.join(paths)+'</svg>'
html='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>数迹 · 真人整行手写对照</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f7f8;color:#193246;font:15px/1.6 "Microsoft YaHei",sans-serif}
main{margin:auto;max-width:1190px;padding:30px 4%}header{border-top:4px solid #096e65;padding-top:15px}h1{font-size:30px;margin:6px 0}
small,footer,p{color:#506878}small{font-weight:bold;color:#00665d}p{margin:5px 0 17px}
nav{display:flex;gap:6px;flex-wrap:wrap}button,select{border:1px solid #c2d5db;border-radius:6px;padding:8px 14px;background:white;font:inherit;color:inherit;cursor:pointer}
button[aria-pressed=true]{background:#11354d;color:white;border-color:#11354d}section{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:7px;padding:17px 0 10px}strong{color:#006d64;font-size:19px}
article,.head{display:grid;grid-template-columns:23% 20% 22% 22% 13%;align-items:center}
article{background:white;border-bottom:1px solid #d7e2e6;min-height:94px;padding:10px 0}
.head{background:#e4eeef;color:#2b4f5f;font-weight:bold;position:sticky;top:0;padding:9px 0}
article>*,.head>*{padding:0 9px}code{font:15px/1.5 Consolas,monospace;overflow-wrap:anywhere}
svg{width:100%;height:46px;display:block}figure{margin:0}figcaption{font:11px/1.7 Consolas,monospace;text-align:center;color:#607685;padding-top:4px}
span{font-size:13px}.ok{color:#00705e}.bad{color:#b0432f}.same{color:#596c7c}b{font-weight:600}
footer{margin:18px 0;font-size:13px}a{color:#006d64}article[hidden]{display:none}
@media(max-width:720px){main{padding:16px}h1{font-size:24px}.head{display:none}article{grid-template-columns:30% 70%;padding:12px;gap:5px 0;margin-bottom:7px}figure{grid-column:1/-1}code{grid-column:1/-1}code:before{content:attr(data-label);display:inline-block;min-width:54px;color:#607685;font:13px "Microsoft YaHei",sans-serif}code,article>*{padding:0}article>b{grid-column:1/-1}button{padding:5px 8px;font-size:13px}}
@media print{article{break-inside:avoid}nav,select{display:none}.head{position:static}}
</style>
<main><header><small>数迹 MathScribe　 /　整行识别实验</small>
<h1>真人笔迹与首次识别结果</h1>
<p>同一条笔迹分别送入两版程序，自动切分并识别。只有整行符号、次序和上下标全部一致才计为正确。表格显示 LaTeX。</p></header>
<nav>'''
groups=[('unseen','新测试组 · 100 条','从 MathWriting 训练分区单独预留的短式。旧版用双 CNN，新版用 InkCNN 与笔画、上下文规则。'),
        ('validation','验证组 · 60 条','开发时用来分析错误并选定方案，单独报告。'),
        ('previous','旧题回测 · 20 条','上一版报告中的 20 道验收题，保留用于版本回测。')]
if final:
    groups=[
        ('blind','新盲测 · 100 条','从 MathWriting 的 train 分区另取，未参与本项目训练和调参。两版使用同一份 InkCNN 权重。'),
        ('unseen','旧题回测 · 100 条','上一轮留出的测试题，已有错误分析，仅用于回测。'),
        ('validation','原验证组 · 60 条','参与开发和方案选择，不计入盲测成绩。'),
        ('dev','新增开发组 · 60 条','参与开发和方案选择，不计入盲测成绩。')]
    html=html.replace('真人笔迹与首次识别结果','InkCNN 整式识别优化对比')
before,after=("ink","ink_final") if final else ("ensemble","ink")
blocks=[]
for name,label,note in groups:
    selected=name==groups[0][0]
    html+=f'<button type="button" data-group="{name}" aria-pressed="{str(selected).lower()}">{label}</button>'
    old=json.loads((out/f'{name}_{before}.json').read_text(encoding='utf8'))
    new=json.loads((out/f'{name}_{after}.json').read_text(encoding='utf8'))
    assert old['ink_sha256']==new['ink_sha256']
    pairs=zip(old['rows'],new['rows'],ev.expressions(name),strict=True)
    stats=Counter()
    rows=[]
    for i,(a,b,(uid,target,sample)) in enumerate(pairs,1):
        assert uid==a['id']==b['id'] and target==a['target']==b['target']
        state,title,color={(False,True):('fix','改对','ok'),(True,False):('lost','改错','bad'),(True,True):('ok','均正确','ok'),(False,False):('miss','仍有误','same')}[a['exact'],b['exact']]
        stats[state]+=1
        row=f'<article data-state="{state}"><figure>{strokes(sample)}<figcaption>{i:02d} · {uid}</figcaption></figure>'
        for k,val in [('目标',target),('旧版',a['output']),('新版',b['output'])]:
            row+='<code data-label="'+k+'">'+escape(val)+'</code>'
        rows.append(row+f'<b class="{color}">{title}</b></article>')
    text=f'整行全对　{old["exact"]}/{new["n"]} → {new["exact"]}/{new["n"]}　（{100*new["exact"]/new["n"]:.1f}%）'
    counts=f'改对 {stats["fix"]} 条，改错 {stats["lost"]} 条。'
    if final:
        mid=json.loads((out/f'{name}_ink_split.json').read_text(encoding='utf8'))
        assert [r["id"] for r in mid["rows"]]==[r["id"] for r in new["rows"]]
        note+=f'仅调整切分时，整行全对 {mid["exact"]}/{mid["n"]}。'
    blocks.append(f'<div id="{name}"'+('' if selected else ' hidden')+f'><section><strong>{text}</strong><span>{counts}</span></section><p>{note}</p>'
                 +'<div class="head"><b>原笔迹 / 样本 ID</b><b>目标</b><b>旧版输出</b><b>新版输出</b><b>变化</b></div>'+''.join(rows)+'</div>')
html+='''<select aria-label="按变化筛选"><option value="all">全部结果</option><option value="fix">改对</option><option value="lost">改错</option><option value="miss">仍有误</option><option value="ok">均正确</option></select></nav>'''+''.join(blocks)+'''
<div id="none" hidden>本组没有符合条件的记录。</div>
<footer>手写数据来自 Google LLC 的 <a href="https://github.com/google-research/google-research/tree/master/mathwriting">MathWriting 2024</a>。选取真人笔迹，等比缩放并绘制为 SVG，本页按 <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/">CC BY-NC-SA 4.0</a> 提供。原始 ID 保留。数字只代表当前子集，分数来自首次推理，未做手动校对。比较时忽略空格及函数名的直立体命令差异。</footer></main>
<script>
const buttons=document.querySelectorAll('nav button'),filter=document.querySelector('select');
function show(){let n=0;document.querySelectorAll('article').forEach(r=>{r.hidden=filter.value!=='all'&&r.dataset.state!==filter.value;if(!r.hidden&&!r.parentElement.hidden)n++});document.querySelector('#none').hidden=n!==0}
buttons.forEach(b=>b.onclick=()=>{buttons.forEach(k=>{k.setAttribute('aria-pressed',String(k===b));document.getElementById(k.dataset.group).hidden=k!==b});filter.value='all';show()});
filter.onchange=show;show();
</script></html>'''
(out/'review.html').write_text(html,encoding='utf8')
print(out/'review.html')
