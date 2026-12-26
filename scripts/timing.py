#!/usr/bin/env python3
"""Retime a storyboard preset. End frames are exclusive."""
from pathlib import Path
import argparse
import json
import math

def main():
    ap = argparse.ArgumentParser(description="按节奏模板的时间比例重排切点，输出左闭右开的帧区间")
    ap.add_argument("episode", type=str.upper, help="V01 至 V15")
    ap.add_argument("--seconds", type=float, help="目标总秒数，默认使用模板时长")
    ap.add_argument("--fps", type=float, default=30)
    ap.add_argument("--reveal", action="store_true", help="按模板换算首卡内图例出现的帧号")
    args = ap.parse_args()
    root = Path(__file__).resolve().parents[1] / 'references'
    def load(name):
        return [d for d in map(json.loads, (root / name).read_text(encoding='utf-8').splitlines())
                if d['episode'] == args.episode]
    src = load('timings.jsonl')
    if not src or 'cuts' not in src[0]:
        ap.error("V01 至 V15 提供连续时间轴，I01 和 I02 按镜头选用")
    frames = [0] + src[0]['cuts']
    fps = args.fps
    duration = frames[-1] / src[0]['fps'] if args.seconds is None else args.seconds
    if not all(math.isfinite(x) and x>0 for x in (fps, duration, duration*fps)):
        ap.error("时长和帧率需要是有限正数")
    total = round(duration*fps)
    cuts = [round(total*f/frames[-1]) for f in frames]
    if any(b<=a for a,b in zip(cuts,cuts[1:])):
        ap.error("时长不足以为每张卡保留至少一帧")
    names = ['引子'] + [d['id']+' '+d['zh'] for d in load('catalog.jsonl')]
    if len(names)+1 != len(cuts):
        ap.error('模板与卡片数不符')
    print(f'{args.episode}  {fps:g} fps  {total} 帧  {total/fps:.3f} 秒  终点帧不含在本段')
    print('帧区间          时长    分镜参考（可替换主题）')
    for a,b,n in zip(cuts,cuts[1:],names):
        print(f'[{a:4d},{b:4d})   {(b-a)/fps:5.2f}s   {n}')
    if args.reveal:
        slot = cuts[2]-cuts[1]
        offsets = src[0]['first_card_reveals']
        starts = [min(slot-1,round(total*v/frames[-1])) for v in offsets]
        print("首卡图例出现的相对帧（从零开始）", *starts)
        print("完整构图停留", slot-starts[-1], "帧")
        if len(set(starts)) < len(starts):
            print("部分图例挤在同一帧，请减少图数或延长卡片。")
    if min(b-a for a,b in zip(cuts[1:],cuts[2:]))/fps<1.2:
        print('短卡少于 1.2 秒，建议减卡或只留大标题。')

if __name__ == '__main__':
    main()
