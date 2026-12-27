#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = ["pillow>=10", "numpy>=1.23"]
# ///
"""Render an offline, layered print project. Only JSON data and local raster assets are read."""
import argparse
import json
import math
from pathlib import Path
import shutil
import tempfile

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / "assets/manual/rail.json"


def load_backend():
    global np, Image, ImageColor, ImageDraw, ImageFont, ImageOps, write_psd
    try:
        import numpy as np
        from PIL import Image, ImageColor, ImageDraw, ImageFont, ImageOps
        from layered import write_psd
    except ImportError as exc:
        raise ValueError("手工制版需要 Pillow 和 NumPy。请按 references/manual.md 配置绘制环境。") from exc


def color(key, palette):
    value = palette.get(key, key)
    rgb = ImageColor.getrgb(value)
    if len(rgb) != 3:
        raise ValueError("请使用不带透明度的 RGB 色值")
    return rgb


def number(value, lo, hi):
    if type(value) not in (int, float) or not lo <= value <= hi:
        raise ValueError(f"数值 {value!r} 应在 {lo} 到 {hi} 之间")
    return value


def noise(rng, size, step):
    # One noise field per physical scale. Keep the same visual scale when resizing.
    w, h = size
    a = rng.standard_normal((max(2, round(h / step)), max(2, round(w / step))),
                            dtype=np.float32)
    if step == 1:
        return a
    return np.asarray(Image.fromarray(a).resize(size, Image.Resampling.BICUBIC))


def print_layer(layer, grain, roughness, rng, unit):
    """Wobble only the inked contours. Apply correlated luminance grain to the pigment."""
    x0, y0, x1, y1 = layer.getchannel("A").getbbox() or (0, 0, 1, 1)
    m = math.ceil(14 * unit * roughness)
    box = (max(0, x0-m), max(0, y0-m), min(layer.width, x1+m), min(layer.height, y1+m))
    part = layer.crop(box)
    pixels = np.array(part)
    w, h = part.size
    if roughness:
        def index(maximum, axis):
            offset = noise(rng, part.size, 1) * .5
            for radius, weight in ((2, .9), (7, 1.15), (23, 1.2)):
                offset += weight * noise(rng, part.size, max(1, unit*radius))
            offset *= unit * roughness
            offset += np.arange(maximum, dtype=np.float32).reshape(axis)
            return np.rint(np.clip(offset, 0, maximum-1)).astype(np.int32)
        pixels = pixels[index(h, (-1, 1)), index(w, (1, -1))]
    if grain:
        light = noise(rng, part.size, 1)
        for radius, weight in ((1.6, .38), (11, .22), (65, .27)):
            light += weight * noise(rng, part.size, max(1, radius*unit))
        light *= grain
        for k in range(3):
            pixels[..., k] = np.clip(pixels[..., k] + light, 0, 255)
    layer.paste(Image.fromarray(pixels), box)
    return layer


def choose_font(text, custom, index, pixels):
    # Check each required character, including Chinese, rather than silently drawing .notdef.
    candidates = [(custom, index)] if custom else [
        ("/System/Library/Fonts/Supplemental/Songti.ttc", 6),
        ("Songti.ttc", 0), ("simsun.ttc", 0), ("msyh.ttc", 0),
        ("NotoSerifCJK-Regular.ttc", 2), ("NotoSansCJK-Regular.ttc", 2),
        ("NotoSerifCJKsc-Regular.otf", 0), ("NotoSansCJKsc-Regular.otf", 0),
        ("SourceHanSerifSC-Regular.otf", 0), ("Times New Roman.ttf", 0),
        ("DejaVuSerif.ttf", 0)]
    for name, face in candidates:
        try:
            font = ImageFont.truetype(str(name), pixels, index=face)
        except (OSError, ValueError):
            continue
        def glyph(ch):
            mask = font.getmask(ch, mode="L")
            return mask.size, bytes(mask)
        missing = glyph(chr(0x10ffff))
        if all(glyph(c) != missing and font.getmask(c).getbbox()
               for c in set(text) if not c.isspace()):
            return font
    raise ValueError("没有能覆盖全部文字的字体。请用 --font 指定本机字体文件，字库合集可加 --font-index。")


def letters(out, spec, string, scale, fill, font_path, index):
    if not string.strip():
        return
    if len(string) > 180 or any(ord(c) < 32 for c in string):
        raise ValueError("每个文字层限一行 180 字，换行请拆成多个字层")
    x, y, w, h = [round(v*scale) for v in spec["box"]]
    if min(x, y) < 0 or min(w, h) < 1 or x+w > out.width+1 or y+h > out.height+1:
        raise ValueError("文字框超出画幅")
    sideways = spec.get("sideways", False)
    vertical = spec.get("vertical", False)
    if sideways and vertical:
        raise ValueError("同一行不能同时竖排与旋转")
    if sideways:
        w, h = h, w
    px = min(768, max(72, 2 * (w if vertical else h)))
    font = choose_font(string, font_path, index, px)
    gap = round(px * number(spec.get("tracking", 0), -.15, 2))
    # Work at extra resolution so narrow strokes and small captions survive resampling.
    runs = []
    pos = 0
    for c in string:
        l, t, r, b = font.getbbox(c)
        runs.append(((px-(r-l))//2-l if vertical else pos, pos if vertical else 0, c))
        pos += (px if vertical else round(font.getlength(c))) + gap
    if pos <= 0 or pos*px > 36_000_000:
        raise ValueError("文字排版面积过大，请减小字距或拆成多行")
    size = (px*3, pos+px*3) if vertical else (pos+px*3, px*3)
    mask = Image.new("L", size)
    draw = ImageDraw.Draw(mask)
    for a, b, ch in runs:
        draw.text((a+px, b+px), ch, font=font, fill=255)
    mask = mask.crop(mask.getbbox())
    factor = number(spec.get("stretch", 1), .4, 2.5)
    shrink = min(w/(mask.width*factor), h/mask.height)
    tw, th = max(1, round(mask.width*factor*shrink)), max(1, round(mask.height*shrink))
    mask = mask.resize((tw, th), Image.Resampling.LANCZOS)
    if sideways:
        mask = mask.transpose(Image.Transpose.ROTATE_270)
        w, h = h, w
        tw, th = mask.size
    dx = {"start": 0, "center": .5, "end": 1}[spec.get("align", "center")]
    left = x+round((w-tw)*(.5 if vertical or sideways else dx))
    top = y+round((h-th)*(dx if vertical or sideways else .5))
    stamp = Image.new("RGBA", mask.size, fill)
    stamp.putalpha(mask)
    out.paste(stamp, (left, top))


def geometric(out, objects, palette, scale):
    draw = ImageDraw.Draw(out)
    for obj in objects:
        kind = obj["type"]
        ink = color(obj["color"], palette)
        points = [round(number(c, -100000, 100000)*scale) for c in obj["points"]]
        if kind == "polygon":
            draw.polygon(points, fill=ink)
        elif kind == "line":
            weight = number(obj.get("weight", 1), .01, 1000)
            draw.line(points, fill=ink, width=max(1, round(scale*weight)), joint="curve")
        elif kind in ("ellipse", "rect"):
            if kind == "ellipse":
                draw.ellipse(points, fill=ink)
            else:
                draw.rectangle(points, fill=ink)
        else:
            raise ValueError(f"未知图形 {kind}")


def raster(out, spec, project_dir, dest, scale):
    # Keep the saved project portable, including after the original directory moves.
    src = (project_dir/spec["src"]).resolve()
    if not src.is_relative_to(project_dir) or not src.is_file():
        raise ValueError("素材必须是工程目录中的本地图片")
    with Image.open(src, formats=["PNG", "JPEG", "WEBP"]) as im:
        if im.width * im.height > 64000000:
            raise ValueError("请先缩小过大的素材")
        art = ImageOps.exif_transpose(im).convert("RGBA")
    x, y, w, h = ([round(c*scale) for c in spec["box"]] if "box" in spec
                  else (0, 0, *out.size))
    if not (0 < w <= out.width*2 and 0 < h <= out.height*2 and w*h <= 36000000):
        raise ValueError("图片框尺寸无效")
    art = ImageOps.contain(art, (w, h), Image.Resampling.LANCZOS)
    out.alpha_composite(art, (x+(w-art.width)//2, y+(h-art.height)//2))
    ref = src.relative_to(project_dir)
    if ref.parts[0] != "media":
        ref = Path("media") / ref
    target = dest/ref
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and target.read_bytes() != src.read_bytes():
        raise ValueError("图片重名，请更改工程素材路径")
    if not target.exists():
        shutil.copyfile(src, target)
    spec["src"] = ref.as_posix()


def render(config, source, dest, args):
    width, height = config["canvas"]
    width, height = number(width, 1, 12000), number(height, 1, 12000)
    w = number(args.width if args.width is not None else config.get("width", 1600), 150, 12000)
    if not isinstance(w, int):
        raise ValueError("像素宽度须为整数")
    scale = w / width
    size = (w, round(height*scale))
    if not 150 <= size[1] <= 12000 or w*size[1] > 32000000:
        raise ValueError("画幅过大或过窄，请调整比例或输出宽度")
    palette, specs = config["palette"], config["layers"]
    if not specs:
        raise ValueError("工程至少要有一层画面或文字")
    if len(specs) > 100 or len(specs)*w*size[1] > 240000000:
        raise ValueError("请减小试印尺寸或合并图层")
    config["width"] = w
    for field in ("title", "subtitle"):
        if getattr(args, field) is not None and not any(
                obj.get("type") == "text" and obj.get("field") == field and
                obj.get("visible", True) for obj in specs):
            raise ValueError(f"工程中没有显示的 {field} 文字层")
    if args.title is not None:
        if not args.title.strip():
            raise ValueError("标题不能为空")
        config["title"] = args.title
    if args.subtitle is not None:
        config["subtitle"] = args.subtitle
    if args.seed is not None:
        config["seed"] = args.seed
    seed = config.get("seed", 1)
    paper = Image.new("RGBA", size, color(config["paper"], palette))
    if paper.getchannel("A").getextrema() != (255, 255):
        raise ValueError("底纸颜色必须不透明")
    print_layer(paper, number(config.get("grain", 5), 0, 80), 0,
                np.random.default_rng(seed), scale)
    layers = [("Paper", paper)]
    composite = paper.copy()
    for i, spec in enumerate(specs, 1):
        visible = spec.get("visible", True)
        if not visible and spec["type"] != "image":
            continue
        layer = Image.new("RGBA", size)
        kind = spec["type"]
        if kind == "text":
            content = config[spec["field"]] if "field" in spec else spec["text"]
            letters(layer, spec, content, scale, color(spec["color"], palette),
                    args.font, args.font_index)
        elif kind == "image":
            raster(layer, spec, source.parent, dest, scale)
            if not visible:
                continue
        elif kind == "shapes":
            geometric(layer, spec["objects"], palette, scale)
        elif kind == "rail":
            if abs(width/height - 5/7) > .001:
                raise ValueError("列车画面按 5∶7 设计，其他画幅请使用自定义图形或本地素材")
            from railway import paint
            paint(layer, spec["part"], palette, seed)
        else:
            raise ValueError(f"未知图层类型 {kind}")
        rng = np.random.default_rng([seed, i])
        print_layer(layer, number(spec.get("grain", 0), 0, 80),
                    number(spec.get("roughness", 0), 0, 8), rng, scale)
        if "offset" in spec:
            shift = Image.new("RGBA", size)
            shift.paste(layer, tuple(round(v*scale) for v in spec["offset"]))
            layer = shift
        layers.append((spec["name"], layer))
        composite.alpha_composite(layer)
    rgb = composite.convert("RGB")
    rgb.save(dest/"cover.png", dpi=(300, 300))
    if not args.png_only:
        write_psd(dest/"cover.psd", layers, rgb)
    small = rgb.resize((150, max(1, round(size[1]*150/w))), Image.Resampling.LANCZOS)
    proof = Image.new("RGB", (312, small.height), "white")
    proof.paste(small)
    proof.paste(small.convert("L"), (162, 0))
    proof.save(dest/"proof.png")
    (dest/"project.json").write_text(json.dumps(config, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    return f"{size[0]} × {size[1]} · {len(layers)} 层 · {args.out}"


def main():
    ap = argparse.ArgumentParser(description="本地手工设计与套色制版。输出 PNG、缩略对照、工程和分层 PSD。")
    ap.add_argument("--project", type=Path, default=DEFAULT, help="本地 JSON 工程，默认山谷列车")
    ap.add_argument("--out", type=Path, required=True, help="新建输出目录，不覆盖已有作品")
    ap.add_argument("--title", help="替换书名")
    ap.add_argument("--subtitle", help="替换副题，空字符串可移除")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--width", type=int, help="目标像素宽度，等比换算高度")
    ap.add_argument("--font", type=Path, help="本机字体 .ttf、.otf 或 .ttc")
    ap.add_argument("--font-index", type=int, default=0)
    ap.add_argument("--png-only", action="store_true", help="试印时跳过 PSD")
    args = ap.parse_args()
    try:
        if args.out.exists() or args.out.is_symlink():
            raise ValueError("输出目录已经存在，请换一个新目录")
        load_backend()
        src = args.project.resolve()
        config = json.loads(src.read_text(encoding="utf-8"))
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=args.out.parent) as tmp:
            dest = Path(tmp)/"art"
            dest.mkdir()
            result = render(config, src, dest, args)
            dest.rename(args.out)
            print(result)
    except (ValueError, TypeError, KeyError, IndexError, AttributeError, OSError, OverflowError) as exc:
        ap.error(str(exc))


if __name__ == "__main__":
    main()
