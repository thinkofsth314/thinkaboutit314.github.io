"""Single-line handwritten expressions: stroke grouping, symbol inference and layout."""
from __future__ import annotations

from html import escape
import re

import numpy as np
import torch
from PIL import Image, ImageDraw

from .preprocessing import canonicalize_ink
from .relation import ROLES
from .pen_refine import refine_groups, refine_keys, refine_layout
from .context import (
    WIDTH, HEIGHT, bounds, crossed, cross_key, pair_brackets,
    operators, layout, function_argument, pen_context,
)
from .taxonomy import MATH90_ROWS, MATH165_ROWS, MATH170, EXTRA5, LATIN

MAX_SYMBOLS = 36
SYMBOLS = {s.key: s for s in MATH170}
TEX = {s.key: s.key for s in MATH170 if s.group == "digit" or s.key in ("x", "y", "z")}
TEX.update({r["key"]: r["latex"].split()[0] for r in MATH90_ROWS})
TEX.update({k:k for k in LATIN})
TEX.update({r["key"]:r["latex"] for r in MATH165_ROWS})
TEX.update(plus="+", minus="-", times=r"\times", div=r"\div", equal="=",
           decimal_point=".", integral=r"\int", pi=r"\pi", sqrt=r"\sqrt{}", sum=r"\sum",
           naturals=r"\mathbb{N}", integers=r"\mathbb{Z}", rationals=r"\mathbb{Q}",
           reals=r"\mathbb{R}", complex=r"\mathbb{C}", parallel=r"\parallel")
TEX.update({s.key: "\\"+s.key for s in EXTRA5})


def separate(strokes):
    """Merge strokes with substantial shared width, ignoring the brush padding."""
    groups = []
    left = right = 0
    for stroke in sorted(strokes, key=lambda line: min(p[0] for p in line)):
        xs = [p[0] for p in stroke]
        x0, x1 = min(xs), max(xs)
        # A near-touch at the edge of an adjacent letter is not an overlap.
        # The vertical line in a plus sign or the dot in ÷ still belongs to it.
        narrower = min(right - left, x1 - x0)
        # A two-stroke h or n may start the arch a few pixels beside its stem.
        min_overlap = -6 if narrower <= 5 else .40 * narrower
        if not groups or right - x0 < min_overlap:
            groups.append([stroke])
            left, right = x0, x1
        else:
            groups[-1].append(stroke)
            right = max(right, x1)
    return groups


def _protect_compounds(service, groups, model):
    """Check touching pairs for a multi-stroke glyph or a trained function word."""
    if not 2 <= len(groups) <= MAX_SYMBOLS:
        return groups
    boxes = [bounds(g) for g in groups]
    candidates = []
    for i, (a, b) in enumerate(zip(boxes, boxes[1:])):
        overlap = min(a[3], b[3]) - max(a[1], b[1])
        if b[0] + 8 <= a[2] and overlap >= .6 * min(a[3]-a[1], b[3]-b[1]):
            candidates.append(i)
    if not candidates:
        return groups
    # Compare both hypotheses in a single batch. Preserve two clear symbols.
    trial = [g for i in candidates for g in (groups[i], groups[i+1], groups[i]+groups[i+1])]
    probs = classify(service, [raster(g, bounds(g)) for g in trial], model)
    merged = []
    joins = set()
    for i, (left, right, pair) in zip(candidates, probs.reshape(-1, 3, probs.shape[-1])):
        if i-1 in joins or pair.max() < .85 or min(left.max(), right.max()) >= .75:
            continue
        a, b = boxes[i:i+2]
        key = service.classes[int(pair.argmax())].key
        if key in FUNCTIONS or b[2]-a[0] <= 1.25*(max(a[3], b[3])-min(a[1], b[1])):
            joins.add(i)
    for i, g in enumerate(groups):
        if i-1 not in joins:
            merged.append(g + groups[i+1] if i in joins else g)
    return merged


def _pen_groups(service, groups, model):
    """Split vertically separated scripts, then check for a stem + bar + stem."""
    refined = []
    for group in groups:
        # An exponent and subscript can occupy the same horizontal slot.
        if refined and len(group)==2:
            up,down = sorted(group,key=lambda line:bounds([line])[1])
            a,b = bounds([up]),bounds([down])
            prev = bounds(refined[-1])
            h=prev[3]-prev[1]
            mid=(prev[3]+prev[1])/2
            if (a[3]+.08*h<b[1] and a[3]<mid+.12*h and b[1]>mid-.12*h
                    and min(a[3]-a[1],b[3]-b[1])>.19*h
                    and max(a[3]-a[1],b[3]-b[1])<.9*h):
                refined.extend([[up],[down]])
                continue
        refined.append(group)
    if len(refined)>MAX_SYMBOLS:
        return groups
    merged = []
    i = 0
    while i < len(refined):
        triple = refined[i:i+3]
        if len(triple)==3 and all(len(g)==1 for g in triple):
            a,b,c = [bounds(g) for g in triple]
            h = min(a[3]-a[1],c[3]-c[1])
            if (h>30 and max(a[2]-a[0],c[2]-c[0])<.45*h
                    and abs(a[1]-c[1])+abs(a[3]-c[3])<.45*h
                    and b[3]-b[1]<.28*h and a[2]+3>=b[0] and c[0]<=b[2]+3
                    and a[1]+.22*h < (b[1]+b[3])/2 < a[3]-.22*h):
                joined = [g[0] for g in triple]
                p = classify(service,[raster(joined,bounds(joined))],model)[0]
                if service.classes[int(p.argmax())].key=="H" and p.max()>.65:
                    merged.append(joined)
                    i+=3
                    continue
        merged.append(refined[i])
        i+=1
    return merged


def raster(strokes, box):
    x0,y0,x1,y1 = box
    canvas = Image.new("L", (x1-x0+8, y1-y0+8), 0)
    draw = ImageDraw.Draw(canvas)
    for stroke in strokes:
        line = [(x-x0+4,y-y0+4) for x,y in stroke]
        draw.line(line, fill=255, width=7, joint="curve")
        for x,y in (line[0],line[-1]):
            draw.ellipse((x-3,y-3,x+3,y+3),fill=255)
    return canonicalize_ink(np.asarray(canvas, dtype=np.float32)/255).canonical


@torch.inference_mode()
def classify(service, images, model):
    if model in ("ink_base", "ink_split", "ink_final"):
        model = "ink"
    if model == "ensemble":
        names = [n for n in ("cnn","cnn_aug") if n in service.available] or service.available
    else:
        names = [model] if model in service.available else []
    if not names:
        raise ValueError("所选模型尚未加载，请检查权重。")
    x = torch.from_numpy(np.stack(images)).unsqueeze(1)
    probs = []
    for name in names:
        m = service.loaded[name]
        scores = m["model"]((x-m["mean"])/m["std"])
        probs.append(scores.softmax(1))
    return torch.stack(probs).mean(0).numpy()


def _validate(items, keys):
    if not isinstance(items,list) or len(items)>MAX_SYMBOLS:
        raise ValueError(f"一行最多 {MAX_SYMBOLS} 个符号。")
    if "l" in keys and "n" in keys:
        keys = [*keys,"ln"]  # explicit transcription of a single joined input
    total = 0
    for item in items:
        if not isinstance(item,dict) or item.get("choice") not in (None,"",*keys):
            raise ValueError("未知的符号选项。")
        if item.get("role","auto") not in ("auto", *ROLES):
            raise ValueError("请选正文、上标或下标。")
        lines = item.get("strokes")
        if not isinstance(lines,list) or not 1 <= len(lines) <= 200:
            raise ValueError("请在写字区留下有效笔画。")
        for stroke in lines:
            if not isinstance(stroke,list) or not stroke:
                raise ValueError("笔画不能为空。")
            total += len(stroke)
            if total > 30000:
                raise ValueError("笔画过多，请分行输入。")
            for p in stroke:
                if (not isinstance(p,list) or len(p)!=2 or
                    any(type(v) is not int for v in p) or
                    not 0<=p[0]<WIDTH or not 0<=p[1]<HEIGHT):
                    raise ValueError("笔画超出画板范围。")


FUNCTIONS = {
    "sin", "cos", "tan", "cot", "sec", "csc", "arcsin", "arccos", "arctan",
    "sinh", "cosh", "tanh", "ln", "log", "exp", "lim", "max", "min", "sup",
    "inf", "det", "dim", "ker", "gcd", "arg",
}


def _tex_join(parts):
    r"""Separate a command and a following letter, e.g. \pi x, and keep dx compact."""
    text = ""
    for piece in parts:
        if piece and piece[0].isalpha() and re.search(r"\\[a-zA-Z]+$", text):
            text += " "
        text += piece
    return text


def _atom(key):
    if key in FUNCTIONS:
        return f'<mi mathvariant="normal">{key}</mi>'
    group = SYMBOLS[key].group
    if group=="digit" or key=="decimal_point":
        tag="mn"
    elif group in ("latin","greek","extra") or key in (
        "pi","naturals","integers","rationals","reals","complex"):
        tag="mi"
    else:
        tag="mo"
    return f"<{tag}>{escape(SYMBOLS[key].glyph)}</{tag}>"


def _combine_functions(groups):
    """Treat consecutive lowercase letter tokens as a function when unambiguous."""
    i = 0
    while i < len(groups):
        word = ""
        name, end = None, i
        for j in range(i, min(i+6,len(groups))):
            g = groups[j]
            k = g["base"]
            if len(k)!=1 or not ("a" <= k <= "z"):
                break
            word += k
            if word in FUNCTIONS:
                name, end = word, j
            if g["sup"] or g["sub"]:
                break
        if name:
            yield dict(groups[end],base=name)
        else:
            yield groups[i]
        i = end+1


def render(tokens):
    """Group sibling scripts onto their preceding base; no nested scripts."""
    groups = []
    for token in tokens:
        role, key = token["position"], token["key"]
        if role=="base":
            groups.append({"base":key,"sup":[],"sub":[]})
        elif not groups:
            raise ValueError("第一个符号必须是正文。")
        else:
            groups[-1][role].append(key)
    parts, nodes = [], []
    for g in _combine_functions(groups):
        key = g["base"]
        tex = "\\"+key if key in FUNCTIONS else TEX[key]
        node = _atom(key)
        subs = []
        for role, mark in (("sub","_"),("sup","^")):
            if g[role]:
                tex += mark+"{"+_tex_join((r"\ln" if k=="ln" else TEX[k]) for k in g[role])+"}"
                subs.append("<mrow>"+"".join(_atom(k) for k in g[role])+"</mrow>")
        if subs:
            tag = "msubsup" if len(subs)==2 else "msup" if g["sup"] else "msub"
            node = f"<{tag}>{node}{''.join(subs)}</{tag}>"
        parts.append(tex)
        nodes.append(node)
    return _tex_join(parts), '<math xmlns="http://www.w3.org/1998/Math/MathML"><mrow>'+''.join(nodes)+'</mrow></math>'


def _ascender(stroke, right_box):
    """Look for a tall l with a shared baseline, excluding a typical flagged 1."""
    a,b,c,d = bounds([stroke])
    x,y,u,v = right_box
    h, nh = d-b, v-y
    if not (.31*h <= nh <= 1.13*h and .24*nh <= u-x <= 1.9*nh):
        return False
    # A hump starting on the same stem is normally a two-stroke h or n.
    if x-a < .12*h or (x<c and nh>.87*h):
        return False
    if c-a > .61*h or not (-.19*h <= x-c <= .70*h):
        return False
    if abs(d-v) > .28*h or b>y+.08*h:
        return False
    # A leading diagonal at the top of 1 is evidence against a lowercase l.
    sx,sy = stroke[0]
    peak = min(stroke,key=lambda p:p[1])
    if sy-peak[1] > .08*h and sy-b < .40*h and peak[0]-sx > .075*h:
        return False
    # Also reject a long serif running across the foot of a numeral.
    stem = [px for px,py in stroke if b+.28*h <= py <= b+.80*h]
    if stem and max(stem)-min(stem) > .36*h:
        return False
    return True


def _n_like(key, scores):
    """Require visual evidence for n even when the competing arch wins."""
    return key=="n" or (key in {"cap","eta","N","h","m","r","M","pi"} and
                        scores.get("n",0) >= .04)


def _joined_pairs(lines):
    """Propose pen-up and cursive joins at the bottom of a tall first stroke."""
    if len(lines)>1:
        left = min(lines,key=lambda line:min(p[0] for p in line))
        rest = [line for line in lines if line is not left]
        if _ascender(left,bounds(rest)):
            yield [left],rest
    elif lines:
        stroke=lines[0]
        a,b,c,d=bounds(lines)
        h=d-b
        if len(stroke)<5 or c-a<.35*h or c-a>1.8*h:
            return
        # A cursive l often turns upwards from its foot into the n stem.
        # Use the beginning of the rise, not every point in the stroke.
        for i in range(1,len(stroke)-2):
            px,py=stroke[i]
            if py < d-.19*h or px > a+.52*h:
                continue
            if stroke[i+1][1]>=py or stroke[i-1][1]>py:
                continue
            first,tail=stroke[:i+1],stroke[i:]
            if bounds([tail])[1] > b+.16*h and _ascender(first,bounds([tail])):
                yield [first],[tail]
            return


def _trailing_cross(lines):
    """Check for two diagonal strokes crossing to the right of a letter."""
    if len(lines) < 3 or not crossed(lines[-2:]):
        return False
    left, _, right, _ = bounds(lines[-2:])
    x0, _, x1, _ = bounds(lines[:-2])
    return x0 < left and x1-left < .28*(right-left)


def _presplit_log(lines, split):
    """Try tighter pen boundaries for an ln prefix followed by a crossed variable."""
    regular = separate(lines) if split else [lines]
    if len(lines)<3 or not _trailing_cross(lines):
        return regular
    prefix = lines[:-2]
    if len(prefix)==1:
        pair = next(_joined_pairs(prefix),None)
        if not pair:
            return regular
        left,right = pair
    else:
        left,right = prefix[:1],prefix[1:]
    if not _ascender(left[0],bounds(right)):
        return regular
    return [left,right,lines[-2:]]


def _ln_boxes(service, items, model):
    """Only split a joined candidate once its second half looks like n."""
    keys=[s.key for s in service.classes]
    if "l" not in keys or "n" not in keys:
        return items
    trial=[]
    for i,item in enumerate(items):
        if item.get("choice") or item.get("role","auto") not in ("auto","base"):
            continue
        for left,right in _joined_pairs(item["strokes"]):
            trial.append((i,left,right))
    if not trial:
        return items
    scores=classify(service,[raster(right,bounds(right)) for _,_,right in trial],model)
    accepted={}
    for (i,left,right),p in zip(trial,scores):
        if _n_like(keys[int(p.argmax())],dict(zip(keys,p))):
            accepted[i]=[dict(strokes=left),dict(strokes=right)]
    return [part for i,item in enumerate(items) for part in accepted.get(i,[item])]


def _natural_log(tokens, protect_pair=False):
    """Resolve visually ambiguous letters without changing the network scores."""
    if not tokens or "l" not in tokens[0]["scores"] or "n" not in tokens[0]["scores"]:
        return
    for i in range(len(tokens)-1):
        left,right=tokens[i:i+2]
        if protect_pair and left["key"]=="lparen" and any(t["key"]=="rparen" for t in tokens[i+2:]):
            continue
        if left["role"] not in ("auto","base") or right["role"] not in ("auto","base"):
            continue
        if left["choice"] not in ("","l") or right["choice"] not in ("","n"):
            continue
        if left["position"]!="base" or not _n_like(right["key"],right["scores"]):
            continue
        if len(left["strokes"])!=1 or not _ascender(left["strokes"][0],right["box"]):
            continue
        if left["key"] not in {"l","I","1","iota","vbar","comma","rparen","prime",
                              "factorial","ell","slash","lparen","j","L","i"}:
            continue
        left["key"],right["key"]="l","n"
        right["position"]="base"
        left["context"]=right["context"]="ln"


def decode(service, payload):
    if not isinstance(payload,dict):
        raise ValueError("输入格式错误。")
    model = payload.get("model", "ensemble")
    items = payload.get("items", [])
    keys = [s.key for s in service.classes]
    _validate(items,keys)
    pending = payload.get("pending",[])
    if pending:
        _validate([{"strokes":pending}],keys)
        if "l" in keys and "n" in keys:
            groups = _presplit_log(pending, payload.get("split"))
        else:
            groups = separate(pending) if payload.get("split") else [pending]
        if payload.get("split") and model in ("ink", "ink_split", "ink_final"):
            groups = _pen_groups(service, groups, "ink")
        if payload.get("split"):
            groups = _protect_compounds(service, groups, model)
            if model in ("ink_split", "ink_final") and len(groups) <= MAX_SYMBOLS:
                def predict(trial):
                    images = [raster(g,bounds(g)) for g in trial]
                    return classify(service,images,"ink")
                groups = refine_groups(groups, predict, keys, MAX_SYMBOLS-len(items))
        items = items + [{"strokes":g} for g in groups]
        _validate(items,keys)
    if not items:
        return {"tokens":[], "latex":"", "mathml":""}
    items = _ln_boxes(service,items,model)
    _validate(items,keys)
    ordered = sorted(items,key=lambda item: bounds(item["strokes"])[0])
    boxes = [bounds(item["strokes"]) for item in ordered]
    images = [raster(item["strokes"],b) for item,b in zip(ordered,boxes)]
    return recognize_boxes(service, images, boxes, ordered, model)


def recognize_boxes(service, images, boxes, ordered, model="ensemble"):
    """Classify pre-segmented symbols, preserving the full distribution per box."""
    keys = [s.key for s in service.classes]
    scores = classify(service, images, model)
    tokens = []
    predicted = [item.get("choice") or keys[int(p.argmax())] for item, p in zip(ordered, scores)]
    for ix,(item,b,p) in enumerate(zip(ordered,boxes,scores)):
        top = np.argsort(-p)
        raw = keys[top[0]]
        probabilities = dict(zip(keys, p.tolist()))
        key = raw
        w,h = b[2]-b[0], b[3]-b[1]
        # Tiny isolated taps are decimal points, and a single flat stroke is a minus.
        if max(w,h)<=14 and "decimal_point" in keys:
            key = "decimal_point"
        elif w>=4*h and len(item["strokes"])<=1 and "minus" in keys:
            key = "minus"
        elif not item.get("choice"):
            following = predicted[ix+1] if ix+1 < len(predicted) else ""
            next_box = boxes[ix+1] if following else None
            key = cross_key(tokens, raw, following, probabilities, b, next_box, item["strokes"])
        chosen = item.get("choice") or key
        requested = item.get("role","auto")
        token = dict(strokes=item["strokes"], box=b, key=chosen, choice=item.get("choice") or "",
                     role=requested if ix else "auto", raw=raw, scores=probabilities,
                     top=[keys[j] for j in top[:3]])
        if chosen != raw and not token["choice"] and chosen in ("x", "times"):
            token["context"] = "cross"
        tokens.append(token)
    pair_brackets(tokens)
    operators(tokens)
    pen = model in ("ink","ink_split","ink_final")
    if pen:
        pen_context(tokens)
    if model == "ink_final":
        layout(tokens,pen=True)
        refine_keys(tokens)
    layout(tokens,pen=pen)
    if model == "ink_final":
        refine_layout(tokens)
    _natural_log(tokens,protect_pair=model=="ink_final")
    for i, token in enumerate(tokens):
        if function_argument(tokens, i):
            token.update(key="x", context="argument")
    if any(t.get("context") in ("ln", "argument") for t in tokens):
        layout(tokens,pen=pen)
        if model == "ink_final":
            refine_layout(tokens)
    latex, mathml = render(tokens)
    return dict(tokens=tokens, latex=latex, mathml=mathml)

