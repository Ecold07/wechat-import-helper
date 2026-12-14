"""Build a self-contained, offline WeChat article import page from local files."""
import argparse
import base64
import io
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageOps

TEMPLATE = Path(__file__).with_name("helper.html")


def require_text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} 应为非空文本")
    return value.strip()


def encode_image(root, relative, width, quality):
    root = root.resolve()
    name = require_text(relative, "图片路径")
    path = (root / name).resolve()
    if Path(name).is_absolute() or not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"请使用稿件目录内的相对路径，找不到可用图片 {name}")
    with Image.open(path, formats=("JPEG", "PNG", "WEBP")) as original:
        if getattr(original, "is_animated", False):
            raise ValueError(f"请使用静态图片 {name}")
        im = ImageOps.exif_transpose(original)
        if im.width > width:
            im.thumbnail((width, math.ceil(width * im.height / im.width)), Image.Resampling.LANCZOS)
        rgba = im.convert("RGBA")
        clean = Image.new("RGB", rgba.size, "white")
        clean.paste(rgba, mask=rgba.getchannel("A"))
        output = io.BytesIO()
        clean.save(output, "JPEG", quality=quality, optimize=True)
        return {"w": clean.width, "h": clean.height,
                "src": "data:image/jpeg;base64," + base64.b64encode(output.getvalue()).decode("ascii")}


def normalize(article, root, width, quality):
    if not isinstance(article, dict) or set(article) - {"title", "summary", "blocks"}:
        raise ValueError("稿件顶层只支持 title、summary 和 blocks")
    data = {"title": require_text(article.get("title"), "title"), "summary": "", "images": []}
    if "summary" in article:
        data["summary"] = require_text(article["summary"], "summary")
    raw = article.get("blocks")
    if not isinstance(raw, list) or not raw:
        raise ValueError("blocks 应为非空数组")
    blocks = []
    for i, block in enumerate(raw, 1):
        label = f"第 {i} 个内容块"
        if isinstance(block, str):
            block = {"text": block}
        if not isinstance(block, dict):
            raise ValueError(f"{label} 格式错误")
        kinds = set(block) & {"heading", "text", "image", "gallery"}
        if len(kinds) != 1:
            raise ValueError(f"{label} 请指定一种内容类型")
        kind = kinds.pop()
        allowed = {kind}
        if kind in ("image", "gallery"):
            allowed.add("caption")
        if set(block) - allowed:
            raise ValueError(f"{label} 多余字段 {set(block) - allowed}")
        value = block[kind]
        if kind in ("text", "heading"):
            blocks.append({"kind": kind, "text": require_text(value, label)})
            continue
        names = [value] if kind == "image" else value
        if not isinstance(names, list) or (kind == "gallery" and len(names) < 2):
            raise ValueError(f"{label} 横滑图集至少需要两张图片")
        item = {"kind": kind, "ids": [], "caption": ""}
        if "caption" in block:
            item["caption"] = require_text(block["caption"], label)
        for name in names:
            item["ids"].append(len(data["images"]))
            data["images"].append(encode_image(root, name, width, quality))
        blocks.append(item)
    if blocks[-1]["kind"] == "heading":
        raise ValueError("末尾小标题后缺少内容")
    return data, blocks


def partition(blocks, images, count=None, target=8_000_000):
    """Keep headings with their next block. Minimize largest contiguous byte estimate."""
    units = []
    pending = []
    for block in blocks:
        pending.append(block)
        if block["kind"] != "heading":
            units.append(pending)
            pending = []
    weights = [sum(len(json.dumps(b, ensure_ascii=False).encode()) + 350 +
                   sum(len(images[k]["src"]) + 500 for k in b.get("ids", []))
                   for b in unit) for unit in units]

    def groups(cap):
        result, total = [[]], 0
        for j, size in enumerate(weights):
            if total and total + size > cap:
                result.append([])
                total = 0
            result[-1].append(j)
            total += size
        return result

    if count is None:
        count = len(groups(target))
    if count < 1 or count > len(units):
        raise ValueError(f"可分为 1 至 {len(units)} 段，不能拆开图集或让小标题单独成段")
    lo, hi = max(weights), sum(weights)
    while lo < hi:
        mid = (lo + hi) // 2
        if len(groups(mid)) <= count:
            hi = mid
        else:
            lo = mid + 1
    parts = groups(lo)
    while len(parts) < count:
        i = max(range(len(parts)), key=lambda j: len(parts[j]))
        cut = len(parts[i]) // 2
        parts[i:i+1] = [parts[i][:cut], parts[i][cut:]]
    return [{"blocks": [b for j in group for b in units[j]],
             "bytes": sum(weights[j] for j in group)} for group in parts]


def build(source, output, parts=None, width=1080, quality=82, target=8_000_000):
    source = source.resolve()
    if output.suffix.lower() != ".html" or output.resolve() == source or output.is_symlink():
        raise ValueError("请选择独立的 .html 输出文件")
    if not (320 <= width <= 4096 and 30 <= quality <= 95 and target > 0):
        raise ValueError("宽度应为 320–4096，质量为 30–95，目标大小应大于零")
    article = json.loads(source.read_text(encoding="utf-8-sig"))
    data, blocks = normalize(article, source.parent, width, quality)
    data["parts"] = partition(blocks, data["images"], parts, target)
    data["target"] = target
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    html = TEMPLATE.read_text(encoding="utf-8").replace("__ARTICLE_JSON__", payload)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html, encoding="utf-8")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("article", type=Path, help="UTF-8 article.json")
    parser.add_argument("-o", "--output", type=Path, default=Path("dist/import.html"))
    parser.add_argument("--parts", type=int, help="exact part count, default automatic")
    parser.add_argument("--target-mb", type=float, default=8, help="soft budget per part, decimal MB")
    parser.add_argument("--width", type=int, default=1080)
    parser.add_argument("--quality", type=int, default=82)
    parser.add_argument("--force", action="store_true", help="replace a previous generated page")
    args = parser.parse_args()
    if args.output.exists() and not args.force:
        parser.error("输出已存在，请换文件名或用 --force 覆盖已生成的页面")
    try:
        data = build(args.article, args.output, args.parts, args.width, args.quality,
                     int(args.target_mb * 1_000_000))
    except (ValueError, OSError, OverflowError, Image.DecompressionBombError) as exc:
        parser.error(str(exc))
    for i, part in enumerate(data["parts"], 1):
        n = sum(len(b.get("ids", [])) for b in part["blocks"])
        warning = "  超过目标，建议调低 --width 或 --quality" if part["bytes"] > data["target"] else ""
        print(f"第 {i} 段 · {n} 张 · 约 {part['bytes']/1e6:.2f} MB{warning}")
    print(args.output.resolve())


if __name__ == "__main__":
    sys.exit(main())
