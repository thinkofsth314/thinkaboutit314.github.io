"""Single-symbol pen input. Only bounded integer pen points cross the UI boundary."""
import json

from PIL import Image, ImageDraw

SIZE = 360
LIMIT = 12000


def pad_image(payload: str) -> Image.Image | None:
    if not isinstance(payload, str) or len(payload) > 200000:
        raise ValueError("笔画数据无效，请清空后重写。")
    try:
        lines = json.loads(payload or "[]")
    except (ValueError, RecursionError) as exc:
        raise ValueError("请清空画板后重新输入。") from exc
    if not isinstance(lines, list) or len(lines) > 128:
        raise ValueError("笔画过多，请只写一个符号。")
    if not lines:
        return None
    image = Image.new("L", (SIZE,SIZE), 255)
    draw = ImageDraw.Draw(image)
    count = 0
    for line in lines:
        if not isinstance(line,list) or not line:
            raise ValueError("存在空笔画。")
        count += len(line)
        if count > LIMIT:
            raise ValueError("笔画过长，请只写一个符号。")
        points = []
        for point in line:
            if (not isinstance(point,list) or len(point)!=2
                    or not all(type(v) is int and 0 <= v < SIZE for v in point)):
                raise ValueError("画板坐标无效。")
            points.append(tuple(point))
        draw.line(points,fill=0,width=15,joint="curve")
        for x,y in (points[0], points[-1]):
            draw.ellipse((x-7,y-7,x+7,y+7),fill=0)
    return image
