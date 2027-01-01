"""Grade saved predictions separately, without sending a label to recognition."""
from pathlib import Path
import argparse, csv, json, re
from collections import Counter

def notation(s):
    # Same spacing / command normalization as MathScribe scripts/evaluate_handwriting.py.
    s = re.sub(r"\\(sin|cos|tan|log|ln|lim)(?![A-Za-z])",r"\1",s)
    return re.findall(r"\\[A-Za-z]+|[^\s]",s)

def describe(t,y):
    if notation(t)==notation(y): return "整式正确"
    if t==r'\ln x': return "ln 的首字母误认"
    if t==r'\sin x': return "sin 的字母误认"
    if t.endswith('+1') and t[:-1]==y[:-1] and y[-1:] in [',',')','|']: return '末尾 1 误认'
    if t==r'a_{1}+b_{1}' and y==r'0_{1}+b_{1}': return 'a 误认为 0'
    return "多处差异或粘连"

def table(path,columns,rows):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(columns)
        w.writerows(rows)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--predictions',type=Path,required=True)
    p.add_argument('--labels',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    pred=json.loads(a.predictions.read_text(encoding='utf8'))
    with a.labels.open(encoding='utf-8-sig') as f:
        refs=list(csv.DictReader(f))
    labels={r['id']:r for r in refs}
    inputs=pred['rows']
    assert len(labels)==len(refs)==len(inputs)
    assert set(labels)=={r['id'] for r in inputs}
    a.out.mkdir(exist_ok=True,parents=True)
    complete={r['id']:r for r in inputs if not r['duplicate_of']}
    rows=[]
    csv_rows=[]
    for r in inputs:
        uid=r['id']
        seen=r['duplicate_of']
        base=complete[seen or uid]
        ref=labels[uid]
        t=ref['target']
        assert base["sha256"]==r["sha256"] and labels[base['id']]['target']==t
        src=r['source']
        old=base['ink']['latex']
        y=base['ink_final']['latex']
        hit=notation(y)==notation(t)
        prior=notation(old)==notation(t)
        category=describe(t,y)
        tokens=base['ink_final']['tokens']
        if seen is None:
            rows.append(dict(id=uid,src=src,q=int(ref['question']),target=t,
                before=old,after=y,prior=prior,hit=hit,category=category,regions=len(tokens)))
        csv_rows.append([uid,src,r['number'],ref['question'],t,'否' if seen else '是',seen or '',
            '' if seen else old,'' if seen else y,'' if seen else int(prior),'' if seen else int(hit),
            '' if seen else len(tokens),'' if seen else ' '.join(s['raw'] for s in tokens),
            '' if seen else ' '.join(s['key'] for s in tokens),'' if seen else ' '.join(s['position'] for s in tokens),
            '重复文件，不计分' if seen else category])
    assert len(set(r['sha256'] for r in inputs))==len(rows)
    def summary(rs):
        prev=sum(r['prior'] for r in rs)
        hits=sum(r['hit'] for r in rs)
        n=len(rs)
        return dict(n=n,before=prev,correct=hits,accuracy=hits/n if n else None,
            fixes=sum(r['hit'] and not r['prior'] for r in rs),
            losses=sum(r['prior'] and not r['hit'] for r in rs))
    def grouped(rs):
        return {**{s:summary([r for r in rs if r['src']==s]) for s in ['PDF','ZIP']},'all':summary(rs)}
    result=grouped(rows)
    questions=[dict(q=q,target=next(r['target'] for r in rows if r['q']==q),**grouped([r for r in rows if r['q']==q]))
        for q in sorted({r['q'] for r in rows})]
    result.update(questions=questions,categories=Counter(r['category'] for r in rows),rows=rows)
    (a.out/'scores.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    table(a.out/'details.csv',['样本ID','来源','页码或图片编号','题号','参考答案','计入统计','与哪份重复','上一版输出','优化版输出','上一版正确','优化版正确','分割格数','模型原始首选','校对后符号','符号位置','结果分类'],csv_rows)
    table(a.out/'by_question.csv',['题号','参考答案','PDF正确数','PDF总数','ZIP正确数','ZIP总数','合计正确','合计样本','整式全对率','上一版正确数'],
        [[t['q'],t['target'],t['PDF']['correct'],t['PDF']['n'],t['ZIP']['correct'],t['ZIP']['n'],t['all']['correct'],t['all']['n'],f"{t['all']['accuracy']:.2%}",t['all']['before']] for t in questions])
    print({k:result[k] for k in ['PDF','ZIP','all','categories']})

if __name__=='__main__':
    main()
