"""Lightweight context rules for already classified handwritten symbols.

Choices made by the writer always win. The original softmax scores, top three
and raw class are retained separately for the editor and evaluation.
"""
from .relation import placement
from .taxonomy import EXTRA5

WIDTH, HEIGHT = 1100, 300
FLAT = {s.key for s in EXTRA5} | {"lparen","lbrack","lbrace","comma","slash","prime","percent","cdot","compose",
        "setminus","leftarrow","factorial","dots","plus", "minus", "times", "div", "equal", "decimal_point", "leq", "geq",
        "lt", "gt", "neq", "approx", "equiv", "to", "implies", "iff", "mapsto",
        "leftright", "pm", "sim", "in", "notin", "subset", "subseteq", "supset",
        "supseteq", "cup", "cap", "wedge", "vee", "oplus", "otimes", "propto"}


def bounds(strokes):
    xs, ys = zip(*(p for stroke in strokes for p in stroke))
    return [max(0, min(xs)-4), max(0, min(ys)-4),
            min(WIDTH, max(xs)+4), min(HEIGHT, max(ys)+4)]


def crossed(lines):
    """Two diagonals of opposite slope spanning the same region."""
    a, b = lines
    left,top,right,bottom = bounds([a,b])
    if not .38 < (right-left)/(bottom-top) < 2.2:
        return False
    slopes = []
    for line in (a,b):
        dx,dy = line[-1][0]-line[0][0],line[-1][1]-line[0][1]
        if abs(dx)<.52*(right-left) or abs(dy)<.52*(bottom-top):
            return False
        slopes.append(dx*dy)
    return slopes[0]*slopes[1] < 0


def function_argument(tokens, i):
    """Accept a variable in place of a close '<' just after a function name."""
    token = tokens[i]
    if (token["choice"] or token["key"] != "lt" or token["raw"] != "lt"
            or token["role"] not in ("auto", "base")
            or "x" not in token["top"]):
        return False
    scores = token["scores"]
    if scores["x"] < .15 or scores["lt"] - scores["x"] > .20:
        return False
    # Function names may be written as one symbol or as separate letters.
    name = ""
    for prev in reversed(tokens[max(0, i-3):i]):
        if prev["position"] != "base":
            break
        name = prev["key"] + name
        if name in {"ln", "log", "sin", "cos", "tan"}:
            return True
    return False


def cross_key(tokens, raw, following, scores, box, next_box, strokes):
    """A variable may end a term. Multiplication needs operands on both sides."""
    if raw not in {"times", "x", "X", "chi"} or "x" not in scores:
        return raw
    if raw == "chi" and scores["x"] <= .08:
        return raw
    prev = tokens[-1] if tokens else None
    raised = next_box is not None and placement(box, next_box)[0] != "base"
    if (prev and prev["key"].isdigit() and following.isdigit() and not raised
            and "times" in scores and len(strokes) == 2
            and placement(prev["box"], box)[0] == "base"):
        # Only force multiplication for a clearly crossed pair of diagonal strokes.
        if crossed(strokes):
            return "times"
    if raw == "X" and scores["X"] > .9 and scores["x"] < .02:
        return raw
    if (not prev or prev["key"] in FLAT or not following or following in FLAT
            or following in {"rparen", "rbrack", "rbrace"} or raised):
        return "x"
    return raw


def _parallel_dashes(strokes):
    """Two similarly directed short bars, vertically separated, can form '='."""
    if len(strokes) != 2:
        return False
    slopes, centers, widths = [], [], []
    for line in strokes:
        dx = line[-1][0] - line[0][0]
        dy = line[-1][1] - line[0][1]
        if abs(dx) < 12 or abs(dy) > .75 * abs(dx):
            return False
        slopes.append(dy / dx)
        widths.append(abs(dx))
        centers.append((line[0][1]+line[-1][1]) / 2)
    return (abs(slopes[0]-slopes[1]) < .35 and min(widths) >= .5 * max(widths)
            and .18 * max(widths) < abs(centers[0]-centers[1]) < max(widths))


def operators(tokens):
    """Use local evidence for relations and unmatched bars. Never change a manual choice."""
    bars = sum(t["key"] == "vbar" for t in tokens)
    for i, t in enumerate(tokens):
        if not i or t["choice"] or t["role"] not in ("auto", "base"):
            continue
        left = tokens[i-1]["key"]
        right = tokens[i+1] if i+1 < len(tokens) else None
        key, p = t["key"], t["scores"]
        if (key == "vbar" and bars == 1 and p.get("1", 0) >= .12
                and left in {"equal", "plus", "minus", "times", "div", "slash"}
                and (not right or right["key"] in FLAT)):
            t.update(key="1", context="operator")
        elif right and left not in FLAT and right["key"] not in FLAT:
            if key == "angle" and "lt" in t["top"] and p["lt"] >= .08:
                t.update(key="lt", context="operator")
            elif (key == "div" and "equal" in p and p["div"] < .50
                  and _parallel_dashes(t["strokes"])):
                t.update(key="equal", context="operator")


def _bracket_side(t):
    """Direction of a tall curved stroke relative to the chord joining its ends."""
    if t["role"] not in ("auto", "base"):
        return None
    if t["key"] in {"lparen", "rparen"}:
        return t["key"]
    if t["choice"] or len(t["strokes"]) != 1 or t["key"] not in {
            "1", "iota", "vbar", "angle", "comma", "l"}:
        return None
    line = t["strokes"][0]
    x0, y0 = line[0]
    x1, y1 = line[-1]
    height = abs(y1-y0)
    if height < 30 or t["box"][2]-t["box"][0] > .58*height:
        return None
    middle = [x-x0-(y-y0)*(x1-x0)/(y1-y0) for x,y in line
              if .25 < (y-y0)/(y1-y0) < .75]
    if not middle or abs(sum(middle)/len(middle)) < .05*height:
        return None
    return "lparen" if sum(middle) < 0 else "rparen"


def pair_brackets(tokens):
    """Only accept a weak parenthesis if the opposite side supports the pair."""
    stack = []
    for i, t in enumerate(tokens):
        side = _bracket_side(t)
        if side == "lparen":
            stack.append(i)
        elif side == "rparen" and stack:
            start = stack.pop()
            opening = tokens[start]
            if start+1 == i or ("lparen" not in opening["top"] and "rparen" not in t["top"]
                                and opening["key"] != "lparen" and t["key"] != "rparen"):
                continue
            for part, key in ((opening, "lparen"), (t, "rparen")):
                if not part["choice"] and part["key"] != key:
                    part.update(key=key, context="bracket")


def common_names(tokens):
    """Recover an ambiguous i/o only inside a complete function with an argument."""
    for index in range(len(tokens)-3):
        first, middle, last, arg = tokens[index:index+4]
        if any(t["role"] not in {"auto","base"} for t in (first,middle,last)):
            continue
        name = (first["key"], last["key"])
        expected = {("s","n"):"i", ("c","s"):"o", ("l","g"):"o"}.get(name)
        if (not expected or middle["choice"] or arg["key"] in FLAT-{"lparen"}
                or arg["role"] not in {"auto","base"}):
            continue
        confusions = {"i":{"1","l","vbar","iota","I"}, "o":{"0","O"}}
        if (middle["key"] in confusions[expected] and expected in middle["top"]
                and middle["scores"][expected] >= .05):
            middle.update(key=expected, context="function")
            for token in (first,last):
                if not token["choice"]:
                    token.setdefault("context","function")


def pen_context(tokens):
    """Mild numerical cues; preserve both bars of an absolute value and explicit edits."""
    common_names(tokens)
    lone = sum(t["key"]=="vbar" for t in tokens)==1
    for i,t in enumerate(tokens):
        if t["choice"] or t["role"] not in {"auto","base"}:
            continue
        prev = tokens[i-1]["key"] if i else ""
        nxt = tokens[i+1]["key"] if i+1<len(tokens) else ""
        k,p = t["key"], t["scores"]
        numeric = nxt.isdigit() or prev.isdigit() or prev=="decimal_point"
        if (lone and k=="vbar" and p.get("1",0)>=.08 and
                (numeric or (not i and nxt in {"plus","minus","times","div","slash"}))):
            t.update(key="1",context="number")
        elif k in {"O","o"} and numeric and "0" in t["top"] and p["0"]>=.2:
            t.update(key="0",context="number")
        elif k=="decimal_point" and len(t["strokes"])==1:
            line=t["strokes"][0]
            dx=abs(line[-1][0]-line[0][0])
            dy=abs(line[-1][1]-line[0][1])
            if dx>=13 and dx>=5*dy and prev and nxt:
                t.update(key="minus",context="operator")


def layout(tokens, pen=False):
    """Assign positions after choosing symbols. A corrected x can carry an exponent."""
    anchor = None
    for i, token in enumerate(tokens):
        key, box = token["key"], token["box"]
        role, relation = placement(anchor, box)
        if pen and anchor is not None and role=="sub":
            # Lowercase letters often sit against a tall capital or digit's baseline.
            h = anchor[3]-anchor[1]
            if abs(box[3]-anchor[3])<=.16*h and box[3]-box[1]>=.54*h:
                role="base"
        if key in {"rparen", "rbrack", "rbrace"} or (pen and key=="equal"):
            role = "base"
        elif key in FLAT:
            # A sign can belong to a script, for example e^{-x}.
            if anchor is None or key not in {"plus", "minus", "to", "equal", "pm"}:
                role = "base"
            elif abs((box[1]+box[3]-anchor[1]-anchor[3])/2) < .34*(anchor[3]-anchor[1]):
                role = "base"
            elif key in {"plus", "minus"} and i+1 < len(tokens):
                # Use the right operand too when the left operand is a short letter.
                nxt = tokens[i+1]["box"]
                if (placement(anchor, nxt)[0] == "base" and
                        abs(box[1]+box[3]-nxt[1]-nxt[3]) < .55*(nxt[3]-nxt[1])):
                    role = "base"
        if token.get("context") in ("ln", "argument", "function"):
            role = "base"
        if token["role"] != "auto":
            role = token["role"]
        if role == "base":
            anchor = None if key in FLAT else box
        token.update(position=role, relation=relation)
