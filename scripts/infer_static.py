"""Frozen MathScribe batch inference on clean one-line scans. Does not load answers."""
from pathlib import Path
from collections import defaultdict
import argparse, hashlib, io, json, re, subprocess, sys, tempfile, zipfile

import numpy as np
from PIL import Image
from scipy import ndimage as ndi
import torch


def sources(pdf, archive):
    # Render visible pixels. Never read a PDF's OCR text or hidden text layer.
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(['pdftoppm','-scale-to','1250','-png',str(pdf),str(Path(tmp)/'p')], check=True)
        pages = sorted(Path(tmp).glob('p-*.png'), key=lambda p:int(p.stem[2:]))
        for i,path in enumerate(pages,1):
            yield 'PDF',i,path.read_bytes()
    with zipfile.ZipFile(archive) as z:
        files = [item for item in z.infolist() if re.fullmatch(r'(?:.*/)?[0-9]+\.png',item.filename,re.I)]
        for item in sorted(files,key=lambda f:int(Path(f.filename).stem)):
            yield 'ZIP',int(Path(item.filename).stem),z.read(item)


def get_ink(raw):
    im = Image.open(io.BytesIO(raw)).convert('RGBA')
    white = Image.new('RGBA',im.size,'white')
    gray = np.asarray(Image.alpha_composite(white,im).convert('L'))
    return np.array(255-gray, dtype=np.uint8)


def tight(a):
    ys,xs = np.where(a>75)
    if not len(xs):
        raise ValueError('Empty scan')
    return a[ys.min():ys.max()+1,xs.min():xs.max()+1].copy()


def components(a, canonicalize):
    # No expected length, alphabet subset, item identity or answer used for segmentation.
    h,w = a.shape
    labels, count = ndi.label(a>75,structure=np.ones((3,3)))
    objects = {}
    for i,(sy,sx) in enumerate(ndi.find_objects(labels),1):
        if np.count_nonzero(labels[sy,sx]==i)>=max(4,h*h*.00006):
            objects[i]=(sx.start,sy.start,sx.stop,sy.stop)
    groups={i:[i] for i in objects}
    # Join a small high disconnected dot to a nearby narrow upright stem.
    for i,(x,y,r,b) in objects.items():
        if b-y>.22*h or r-x>.47*h or b>.38*h:
            continue
        candidates=[]
        for j,(l,t,u,v) in objects.items():
            if j==i or t<b or t-b>.43*h or v-t<.35*h or v-t<1.9*(u-l):
                continue
            dx=abs(x+r-l-u)/2
            if dx<=.37*h:
                candidates.append((dx+.25*(t-b),j))
        if candidates:
            groups[min(candidates)[1]].extend(groups.pop(i))
    records=[]
    scale=min(960/w,130/h)
    for ids in groups.values():
        x,y,r,b = zip(*(objects[i] for i in ids))
        rect = [min(x), min(y), max(r), max(b)]
        x,y,r,b=rect
        region = np.s_[y:b,x:r]
        mask = np.isin(labels[region],ids)
        ink = np.where(ndi.binary_dilation(mask),a[region],0).astype(np.float32)/255
        glyph=canonicalize(ink).canonical
        box=[round(550+(x-w/2)*scale),round(150+(y-h/2)*scale),
             round(550+(r-w/2)*scale),round(150+(b-h/2)*scale)]
        records.append((rect,box,glyph))
    records.sort(key=lambda q:q[0][0])
    return records


def main():
    arg=argparse.ArgumentParser(description=__doc__)
    for s in ('project','pdf','zip','out'):
        arg.add_argument('--'+s,required=True,type=Path)
    cfg=arg.parse_args()
    sys.path.insert(0,str(cfg.project/'src'))
    from mathassistant.expression import recognize_boxes
    from mathassistant.inference import ModelService
    from mathassistant.preprocessing import canonicalize_ink
    torch.set_num_threads(2)
    model=ModelService(cfg.project/'models_math170','math170',include_ink=True)
    assert len(model.classes)==170 and 'ink' in model.available
    cfg.out.mkdir(exist_ok=True,parents=True)
    thumbs=cfg.out/'crops'
    thumbs.mkdir(exist_ok=True)
    rows,seen=[],{}
    for src,num,raw in sources(cfg.pdf,cfg.zip):
        name=f'{src}-{num:02d}'
        ink=tight(get_ink(raw))
        finger=hashlib.sha256(str(ink.shape).encode()+ink.tobytes()).hexdigest()
        row=dict(id=name,source=src,number=num,sha256=finger,duplicate_of=seen.get(finger))
        if row['duplicate_of']:
            rows.append(row)
            print(name,'duplicate',row['duplicate_of'])
            continue
        seen[finger]=name
        Image.fromarray(255-ink).save(thumbs/(name+'.png'))
        regions=components(ink,canonicalize_ink)
        rects,boxes,glyphs=zip(*regions)
        # Same static interface as scripts/evaluate_expressions.py. No pen order is inferred.
        items=[{'strokes':[]} for _ in boxes]
        row.update(crops=rects,shape=list(ink.shape),boxes=boxes)
        for mode in ('ink','ink_final'):
            d=recognize_boxes(model,list(glyphs),list(boxes),items,model=mode)
            row[mode]=dict(latex=d['latex'],tokens=[
                dict(key=t['key'],raw=t['raw'],position=t['position'],top=t['top'],
                     scores=[round(t['scores'][k],5) for k in t['top']]) for t in d['tokens']])
        rows.append(row)
        print(name,len(regions),row['ink']['latex'],'=>',row['ink_final']['latex'])
    report=dict(model_sha256=hashlib.sha256(model.ink_path.read_bytes()).hexdigest(),
                samples=len(rows),unique=len(seen),rows=rows)
    (cfg.out/'predictions.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print('total',len(rows),'unique',len(seen))


if __name__=='__main__':
    main()
