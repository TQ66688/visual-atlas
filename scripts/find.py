#!/usr/bin/env python3
"""Search Visual Atlas locally by name, tag, technique, or color."""
import argparse
import json
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "references"


def norm(s):
    s = unicodedata.normalize("NFKD", s.casefold()).replace("ø", "o")
    return "".join(c for c in s if c.isalnum())


def rank(d, raw):
    keys = [norm(d[k]) for k in ("id", "zh", "en")]
    alt = [norm(a) for a in d["aliases"].split()]
    context = [norm(d[k]) for k in ("topic", "episode", "aliases")]
    full = [norm(d[k]) for k in ("seen", "use", "avoid")] + [norm(c) for c in d["colors"]]
    if raw in keys:
        return 100
    if raw in alt:
        return 90
    for fields, weight in ((keys, 55), (context, 25), (full, 10)):
        if any(raw in s for s in fields):
            return weight
    return 0


def main():
    ap = argparse.ArgumentParser(description="Visual Atlas · 词间空格为且，多个方向用 | 分隔并加引号")
    ap.add_argument("query", nargs="*", help="中英文、别名、编号、色值或技法")
    ap.add_argument("-e", "--episode", help="V01 至 V15、I01 或 I02")
    ap.add_argument("--list", action="store_true", help="按主题分组列出条目")
    ap.add_argument("--json", action="store_true", help="输出 JSON 数组")
    ap.add_argument("--limit", type=int, help="最多显示几条，未指定则返回全部匹配")
    args = ap.parse_args()
    if (not args.episode and not getattr(args, "covers", False)
            and " ".join(args.query).strip().casefold() in
            {"手工设计", "手工设计模式", "手工制版", "手排", "分层psd", "分层 psd", "manual design"}):
        if args.json:
            print(json.dumps([{"mode": "manual", "guide": "references/manual.md",
                               "script": "scripts/manual.py"}], ensure_ascii=False))
        else:
            print((ROOT / "manual.md").read_text(encoding="utf-8"))
        return
    if args.limit is not None and args.limit < 1:
        ap.error("limit 应大于零")
    items = [json.loads(s) for s in (ROOT / "catalog.jsonl").read_text(encoding="utf-8").splitlines()]
    if args.episode:
        ep = args.episode.strip().upper()
        if ep not in {d["episode"] for d in items}:
            ap.error("组号范围是 V01 至 V15、I01 或 I02")
        items = [d for d in items if d["episode"] == ep]
    words = [[norm(t) for t in group.split() if norm(t)] for group in " ".join(args.query).split("|")]
    if args.query and not all(words):
        ap.error("请填写可检索的词")
    if args.query:
        def score(d):
            return max(sum(scores) if all(scores) else 0 for group in words
                       for scores in [[rank(d, t) for t in group]])
        rated = sorted(((score(d), d) for d in items), key=lambda r: -r[0])
        items = [d for v, d in rated if v]
    if args.limit:
        items = items[:args.limit]
    if args.json:
        print(json.dumps(items, ensure_ascii=False, indent=2))
    elif not items:
        print("没有匹配。可缩短关键词，或用 --list 检查库中的名称。")
    elif args.list or (not args.query and not args.episode):
        for ep in dict.fromkeys(d["episode"] for d in items):
            group = [d for d in items if d["episode"] == ep]
            print(ep, group[0]['topic'])
            print("  " + " · ".join(d['id'][-2:] + ' ' + d['zh'] for d in group))
    else:
        for d in items:
            print(d["id"], d["topic"], "／", d["zh"], d["en"])
            print("  观察", d["seen"])
            print("  转译", d["use"])
            print("  辨析", d["avoid"])
            print("  参考色", *d["colors"])
            print("  示意图", "assets/plates/" + d["id"] + ".webp")


if __name__ == "__main__":
    main()
