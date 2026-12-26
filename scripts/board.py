#!/usr/bin/env python3
"""Build a portable style chooser using the shortlisted catalog entries."""
import argparse
import base64
import json
from pathlib import Path
import string

ROOT = Path(__file__).resolve().parents[1]
MARK = "__CHOICE_DATA__"


def clean(value):
    value = value.strip()
    if not value:
        raise argparse.ArgumentTypeError("内容不能为空")
    return value


def prepare(brief, shortlist):
    if not 2 <= len(shortlist) <= 5:
        raise ValueError("选图页需要 2 到 5 个候选方向")
    rows = (ROOT / "references" / "catalog.jsonl").read_text(encoding="utf-8").splitlines()
    library = {d["id"]: d for d in map(json.loads, rows)}
    unique, options = set(), []
    for letter, (ref, idea, why) in zip(string.ascii_uppercase, shortlist):
        key = ref.upper()
        if key not in library:
            raise ValueError(f"未知条目 {ref}，请先用 find.py --list 核对编号")
        if key in unique:
            raise ValueError(f"重复条目 {key}，请选不同的视觉方向")
        unique.add(key)
        item = library[key]
        img = (ROOT / "assets" / "plates" / (key + ".webp")).read_bytes()
        options.append(dict(key=letter, id=key, zh=item["zh"], en=item["en"],
                            idea=idea, why=why, img="data:image/webp;base64," +
                            base64.b64encode(img).decode("ascii")))
    return {"brief": brief, "options": options}


def main():
    ap = argparse.ArgumentParser(description="把已挑选的方案排成离线选择页，首项为推荐。")
    ap.add_argument("--brief", type=clean, required=True, help="准确保留主体、交付物和硬约束")
    ap.add_argument("--option", nargs=3, metavar=("编号", "本次画面", "选用理由"),
                    action="append", type=clean, required=True)
    ap.add_argument("--out", type=Path, required=True, help="使用新的 HTML 文件名")
    args = ap.parse_args()
    try:
        if args.out.suffix.lower() != ".html":
            raise ValueError("输出路径须以 .html 结尾")
        data = prepare(args.brief, args.option)
        template = (ROOT / "assets" / "board.html").read_text(encoding="utf-8")
        if template.count(MARK) != 1:
            raise ValueError("选择页模板缺失数据插槽或存在重复插槽")
        # No user-authored markup is interpreted inside the data block.
        encoded = json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace("<", r"\u003c")
        with args.out.open("x", encoding="utf-8") as f:
            f.write(template.replace(MARK, encoded))
        print(args.out.resolve())
        for d in data["options"]:
            print(d["key"], d["id"], d["zh"], d["idea"], d["why"])
    except (OSError, ValueError) as exc:
        ap.error(str(exc))


if __name__ == "__main__":
    main()
