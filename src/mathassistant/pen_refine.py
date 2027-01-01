"""Second look at ambiguous pen boundaries and letters in a line of math."""
from .context import bounds, FLAT, _parallel_dashes


def _near(a, b):
    """Allow a small horizontal pen lift relative to letter height."""
    ax, ay, ar, ab = a
    bx, by, br, bb = b
    h = max(ab-ay, bb-by)
    overlap = min(ab,bb)-max(ay,by)
    if min(ab-ay,bb-by)<.54*h and min(ar-ax,br-bx)<.4*h and max(ar-ax,br-bx)<.6*h:
        return bx-ar+8<=.22*h and overlap>=-.44*h
    return (bx-ar+8 <= min(15, .25*h+2) and br-ax <= 1.45*h
            and overlap >= .38*min(ab-ay,bb-by))


def _join(a, b, whole, group):
    k, left = a
    j, right = b
    word, score = whole
    if word=="equal" and score>.65 and _parallel_dashes(group):
        return True
    if word in {"i","j"} and score>.58 and min(bounds([s])[3]-bounds([s])[1] for s in group)<22:
        return True
    if j in {"slash","setminus"} or (k in {"X","x","Y","y"} and word in {"x","X"}):
        return False
    # A letter stem and an angle can both be very confident when classified alone.
    stem = {"1","vbar","l","I","slash","iota"}
    if k in stem and j=="lt" and word in {"K","k","kappa"} and score>.35:
        return True
    if k in {"lparen","rparen","equal","plus","minus"} or j in {"equal","plus","minus","rparen"}:
        return False
    if k.isdigit() and j.isdigit() and min(left,right)>.55:
        return False
    if word not in set("ABDEFHIKLMNPRTUVWXYbdhjklnprtwxy") | {"times","pi","lambda"}:
        return False
    if min(left,right)>.72:
        return False
    if word in {"x","times","X","p","P"} and (k in stem or left<.34) and right<.64:
        return score>.32
    if k not in stem and j not in stem and min(left,right)>.45:
        return False
    return score>.57 and score>min(left,right)+.05


def _two_parts(left, right):
    a,b,c,d = bounds(left)
    x,y,u,v = bounds(right)
    w, h = c-a, d-b
    # A raised or lowered mark to the right. Ignore dots, crossbars and vertical stems.
    if min(w,h,u-x,v-y)<17 or x<a+.37*w or u<c+.05*w:
        return False
    return (v-y < .94*h and abs(v+y-b-d)>.48*h and
            (y>b+.35*h or v<d-.35*h))


def refine_groups(groups, predict, keys, limit):
    """Batch alternative cuts and joins. Each original group is consumed at most once."""
    cuts, joins = {}, {}
    for i,g in enumerate(groups):
        if 2<=len(g)<=5:
            for j in range(1,len(g)):
                if _two_parts(g[:j],g[j:]):
                    cuts.setdefault(i,[]).append((g[:j],g[j:]))
        if i and len(groups[i-1])+len(g)<=4:
            joined = groups[i-1]+g
            a,b = bounds(groups[i-1]),bounds(g)
            overlap = min(a[2],b[2])-max(a[0],b[0])-8
            same_column = overlap>.4*min(a[2]-a[0]-8,b[2]-b[0]-8)
            small_script = (b[3]-b[1]<.55*(a[3]-a[1]) and b[1]>.5*(a[1]+a[3])
                            and b[0]>.5*(a[0]+a[2]))
            if (same_column and _parallel_dashes(joined)) or (not small_script and _near(a,b)):
                joins[i-1] = joined
    if not (cuts or joins):
        return groups
    trial = list(groups) + list(joins.values())
    trial.extend(g for choices in cuts.values() for pair in choices for g in pair)
    probs = predict(trial)
    best = {id(g):(keys[int(p.argmax())],float(p.max())) for g,p in zip(trial,probs)}
    out = []
    i = 0
    while i<len(groups):
        g = groups[i]
        k, score = best[id(g)]
        if i in joins and _join((k,score),best[id(groups[i+1])],best[id(joins[i])],joins[i]):
            out.append(joins[i])
            i+=2
            continue
        splits = []
        for left,right in cuts.get(i,[]):
            a,p = best[id(left)]
            b,q = best[id(right)]
            if (a.isalnum() and len(a)==1 and b.isalnum() and len(b)==1
                    and p>.51 and q>.38 and (score<.55 or p*q>.68)
                    and k not in {"equal","plus","times","x","X","i","j","div"}):
                splits.append((p*q,left,right))
        if splits and len(out)+len(groups)-i<limit:
            out.extend(max(splits,key=lambda s:s[0])[1:])
        else:
            out.append(g)
        i+=1
    return out


def refine_keys(tokens):
    """Re-rank only close candidates. Keep the original distribution for the editor."""
    raw = [t["key"] for t in tokens]
    upper = sum(k.isupper() and len(k)==1 for k in raw)
    lower = sum(k.islower() and len(k)==1 for k in raw)
    relations = {"equal","lt","gt","leq","geq","neq"}
    calcs = relations | {"plus","minus","times","div","slash"}
    bars = [i for i,k in enumerate(raw) if k=="vbar"]
    for i,t in enumerate(tokens):
        if t["choice"] or t["role"] not in {"base","auto"}:
            continue
        k = raw[i]
        p = t["scores"]
        prev = raw[i-1] if i else ""
        nxt = raw[i+1] if i+1<len(tokens) else ""
        def offer(candidate, minimum, context="letter"):
            if candidate in t["top"] and p[candidate] >= minimum:
                t.update(key=candidate,context=context)

        if k=="vbar":
            # Two separated bars may delimit |x|. Adjacent bars next to a digit may be 11.
            run = bars[-1]-bars[0]+1==len(bars)
            if run and (prev in calcs or nxt in calcs or
                        any(r.isdigit() for r in raw[max(0,bars[0]-1):bars[-1]+2])):
                if prev in relations and len(nxt)==1 and nxt.isupper() and upper>=2:
                    offer("I",.04)
                else:
                    offer("1",.065,"number")
        elif k=="0" and nxt=="lparen" and (not prev or prev in calcs):
            offer("O",.12)
        elif k in {"naturals","reals","integers","rationals","complex"} and (
                prev.isalnum() and len(prev)==1 and p[k]<.75):
            offer({"naturals":"N","reals":"R","integers":"Z","rationals":"Q","complex":"C"}[k],.21)
        elif k in {"cup","cap","vee","wedge","subset"} and (not prev or not nxt or prev in calcs or nxt in calcs):
            offer({"cup":"U","cap":"n","vee":"V","wedge":"A","subset":"C"}[k],.10)
        elif k=="emptyset" and prev=="equal" and p[k]<.52:
            offer("0",.13,"number")
        elif k=="rho" and nxt=="lparen" and p[k]<.6:
            offer("p",.16)
        elif k=="x" and upper and lower==1 and not (prev.isdigit() or nxt.isdigit()) and p["x"]<.55:
            offer("X",.17)
        elif k=="K" and (prev in {"lt","gt","lparen"} or nxt in {"lt","gt"}) and (
                upper==1 or lower or (prev in relations and nxt in relations)):
            offer("k",.13)
        elif k=="P" and (prev in relations or nxt in relations or nxt=="rparen"):
            # A lowercase p typically has a descender below the neighbouring baseline.
            ref = next((r["box"] for r in tokens if r is not t and
                        (r["key"].isdigit() or r["key"] in {"lparen","rparen"})), None)
            if ref and t["box"][3]>ref[3]+.09*(ref[3]-ref[1]):
                offer("p",.21)
        elif len(k)==1 and k.isalpha() and t["position"]=="base" and k!="x":
            if k.islower() and upper>=2 and lower==1 and not prev.isdigit():
                offer(k.upper(),.28)
            elif k.isupper() and lower and upper==1 and p[k]<.55:
                offer(k.lower(),.27)


def refine_layout(tokens):
    """Recover a short baseline letter before a power or beside a taller glyph."""
    for i,t in enumerate(tokens):
        if not i or t["role"]!="auto" or t["position"]!="sub":
            continue
        prev=tokens[i-1]
        if prev["position"]!="base" or prev["key"] in FLAT:
            continue
        _,y,_,b = t["box"]
        _,y0,_,b0 = prev["box"]
        h = b0-y0
        k = t["key"]
        if len(k)!=1 or not k.isalpha() or (i+1<len(tokens) and
                tokens[i+1]["position"]=="sup" and tokens[i+1]["box"][0]<t["box"][2]-.25*h):
            continue
        # A coefficient followed by a lowercase letter is usually implicit multiplication.
        coefficient = prev["key"].isdigit() and k.islower() and b-y>.37*h
        aligned = abs(b-b0)<.13*h and b-y>.47*h
        tall = b-y>.82*h and b-b0<.32*h
        if aligned or tall or (coefficient and b-b0<.35*h):
            t.update(position="base",context=t.get("context","baseline"))
